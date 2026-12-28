#!/usr/bin/env python3
"""
Generate the breakup-model sources and the Make/ files of liblienSpray from the
OpenFOAM source tree that is currently sourced ($FOAM_SRC).

Why a generator instead of a copy of ReitzKHRT.C in git: the breakup model must
match the exact OpenFOAM build it is compiled against (v14 build 7b05503f98a8 on
the laptop and on PARAM Ganga). The script takes that build's own ReitzKHRT (and
dynamicLagrangian) and applies small, checked edits, so nothing is retyped from
another version.

It creates
    breakup/safeKHRT.{H,C}   ReitzKHRT + guard against a parcel at rest
                             (fixes the v14 floating point exception on step 1);
                             B0, B1, CRT read from cloudProperties as usual.
    breakup/lienKHRT.{H,C}   same guard + Nagaoka & Kawamura corrections:
                             B0, B1, CRT computed per parcel from the local gas
                             Weber number, Lien et al. 2024 Eqs. (33)-(35).
    breakup/makeLienBreakupModels.C   registers both for the spray cloud
    phaseChange/SpaldingEvaporation.{H,C}   LiquidEvaporationBoil with Spalding
                             evaporation (mass-fraction B_M, film density by the
                             1/3 rule) and the vapour diffusivity at the cell
                             pressure (stock uses the vapour pressure in Sc)
    phaseChange/LiquidEvaporationBoilPc.{H,C}   LiquidEvaporationBoil with ONLY the
                             pressure fix: D and rhos at the cell pressure (to
                             measure the effect of the stock Schmidt number alone)
    phaseChange/makeLienPhaseChangeModels.C   registers both for the spray cloud
    les/dynamicLagrangianSI.{H,C}   LES model dynamicLagrangian with flm and fmm
                             in their real units, m^4/s^4. Stock v14 creates them
                             dimensionless, so its own flm equation fails the
                             dimension check on step 1 and the model cannot run.
    les/makeLienLESModels.C  registers dynamicLagrangianSI for compressible flow
    Make/files, Make/options

Every edit is checked; if the v14 source does not look as expected the script
stops with a message instead of producing wrong code.

Usage (after `source <OpenFOAM-14>/etc/bashrc`):
    python3 generate.py          (Allwmake calls it)
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BREAKUP_DIR = os.path.join(HERE, "breakup")
LES_DIR = os.path.join(HERE, "les")
PHASE_DIR = os.path.join(HERE, "phaseChange")
MAKE_DIR = os.path.join(HERE, "Make")


def die(msg):
    sys.exit("generate.py: ERROR: " + msg)


def read(path):
    with open(path) as fh:
        return fh.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)
    print("  wrote " + os.path.relpath(path, HERE))


def find_files(root, predicate):
    """Real source files under root that match predicate.

    A compiled OpenFOAM tree has an lnInclude/ folder in every library, holding
    a link to each of the library's .H/.C files, so every file appears twice.
    lnInclude/ is skipped, and any other link is counted once (by real path).
    """
    hits, seen = [], set()
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x != "lnInclude"]
        for f in files:
            p = os.path.join(d, f)
            rp = os.path.realpath(p)
            if rp in seen:
                continue
            if predicate(p, f):
                seen.add(rp)
                hits.append(p)
    return sorted(hits)


def find_one(root, name):
    hits = find_files(root, lambda p, f: f == name)
    if len(hits) != 1:
        die("expected exactly one %s under %s, found %d: %s" % (name, root, len(hits), hits))
    return hits[0]


def grep_files(root, pattern, exts=(".H", ".C")):
    rx = re.compile(pattern)
    return find_files(root, lambda p, f: f.endswith(exts) and rx.search(read(p)) is not None)


def match_close(text, i, open_c, close_c):
    """index of the bracket closing the one at text[i]"""
    depth = 0
    for j in range(i, len(text)):
        if text[j] == open_c:
            depth += 1
        elif text[j] == close_c:
            depth -= 1
            if depth == 0:
                return j
    die("unbalanced %s%s" % (open_c, close_c))


# --------------------------------------------------------------------------- #
# the two code blocks inserted into ReitzKHRT::update()
# --------------------------------------------------------------------------- #

GUARD = """
    // ---- liblienSpray: no breakup for a parcel at rest ----
    // A parcel injected at t = 0 (flow-rate profile = 0) has U = 0 in still
    // gas, so trajectory = U/mag(U) below is 0/0 (FPE in stock v14) and the
    // KHindex branch gives d = 0. Skipping breakup for this one step is exact:
    // a droplet with zero velocity has zero Weber number and cannot break up.
    if (Urmag < vSmall || mag(U) < vSmall)
    {
        return false;
    }
"""

NAGAOKA = """
    // ---- liblienSpray: Nagaoka & Kawamura corrections ----
    // Lien et al., Fuel 357 (2024) 129708, Eqs. (33)-(35), with We = weGas
    // (OpenFOAM's KH-RT gas Weber number, 0.5*rhoc*Urmag^2*d/sigma, i.e. based
    // on the droplet radius as in Reitz's WAVE model).
    //   B0  = 0.61 (1 - 1.43 (rhoc/rho)^0.2 exp(-We/10))
    //   B1  = 161.7 sqrt(rhoc/rho) min(1, (15/We)^0.8)
    //   CRT = max(0.2, 0.11 sqrt(We))
    // The B0, B1 and CRT entries in cloudProperties are not used.
    const scalar rhoRatioLien = rhoc/rho;
    const scalar b0L =
        0.61*(1.0 - 1.43*pow(rhoRatioLien, 0.2)*exp(-weGas/10.0));
    const scalar b1L =
        161.7*sqrt(rhoRatioLien)*min(1.0, pow(15.0/max(weGas, vSmall), 0.8));
    const scalar cRTL = max(0.2, 0.11*sqrt(weGas));
"""

CONSTANT = """
    // ---- liblienSpray (safeKHRT): constants from cloudProperties ----
    const scalar b0L = b0_;
    const scalar b1L = b1_;
    const scalar cRTL = cRT_;
"""


def patch_update(text, coeff_block):
    i = text.find("::update")
    if i < 0 or text.find("::update", i + 1) >= 0:
        die("ReitzKHRT.C: expected exactly one ::update definition")

    # return type must be bool (we insert 'return false')
    head = text[text.rfind("template", 0, i):i]
    if "bool" not in head:
        die("ReitzKHRT.C: update() does not return bool - check the v14 source")

    p = text.index("(", i)
    q = match_close(text, p, "(", ")")
    params = text[p:q + 1]
    for name in ("Urmag", "rhoc", "rho", "U"):
        if not re.search(r"\b%s\b" % name, params):
            die("ReitzKHRT.C: update() has no parameter named '%s'" % name)

    b = text.index("{", q)
    e = match_close(text, b, "{", "}")
    body = text[b + 1:e]

    m = re.search(r"^[ \t]*(const[ \t]+)?scalar[ \t]+weGas[ \t]*=[^;]*;[ \t]*\n", body, re.M)
    if not m:
        die("ReitzKHRT.C: could not find the 'scalar weGas = ...;' line in update()")
    before, after = body[:m.end()], body[m.end():]

    for v in ("b0_", "b1_", "cRT_"):
        if re.search(r"\b%s\b" % v, before):
            die("ReitzKHRT.C: %s is used before weGas is computed" % v)
        if not re.search(r"\b%s\b" % v, after):
            die("ReitzKHRT.C: %s not used in update() - source differs from expected" % v)

    after = re.sub(r"\bb0_\b", "b0L", after)
    after = re.sub(r"\bb1_\b", "b1L", after)
    after = re.sub(r"\bcRT_\b", "cRTL", after)

    if "U/mag(U)" not in after.replace(" ", ""):
        print("  note: 'U/mag(U)' not found in update(); the guard is still inserted")

    return text[:b + 1] + GUARD + before + coeff_block + after + text[e:]


def make_model(src_H, src_C, cls, coeff_block, note):
    banner = ("// GENERATED by liblienSpray/generate.py from\n"
              "//   %s\n"
              "// (OpenFOAM, GNU GPL v3). Do not edit: re-run generate.py.\n"
              "// %s\n") % (os.path.dirname(src_C), note)
    H = read(src_H)
    C = read(src_C)
    if "ReitzKHRT" not in H or "ReitzKHRT" not in C:
        die("unexpected ReitzKHRT sources")
    C = patch_update(C, coeff_block)
    H = H.replace("ReitzKHRT", cls)
    C = C.replace("ReitzKHRT", cls)
    write(os.path.join(BREAKUP_DIR, cls + ".H"), banner + H)
    write(os.path.join(BREAKUP_DIR, cls + ".C"), banner + C)


# --------------------------------------------------------------------------- #
# registration of the new models for the spray cloud
# --------------------------------------------------------------------------- #

def make_registration(lag_root):
    regs = grep_files(lag_root, r"makeBreakupModelType\s*\(\s*ReitzKHRT\s*,")
    if len(regs) != 1:
        die("expected one file registering ReitzKHRT, found: %s" % regs)
    reg_h = regs[0]
    reg_text = read(reg_h)
    m = re.search(r"#define\s+(\w+)\s*\(\s*(\w+)\s*\)", reg_text)
    if not m:
        die("could not find the registration macro in %s" % reg_h)
    macro = m.group(1)

    callers = grep_files(lag_root, r'#include\s+"%s"' % re.escape(os.path.basename(reg_h)), exts=(".C",))
    cloud_type, includes = None, []
    for c in callers:
        t = read(c)
        mm = re.search(r"^\s*%s\s*\(\s*(\w+)\s*\)\s*;" % macro, t, re.M)
        if mm:
            cloud_type = mm.group(1)
            includes = [l for l in t.splitlines()
                        if l.strip().startswith("#include") and os.path.basename(reg_h) not in l]
            break
    if cloud_type is None:
        die("could not find where %s(...) is used" % macro)

    defs = grep_files(lag_root, r"#define\s+makeBreakupModelType\b", exts=(".H",))
    if len(defs) != 1:
        die("expected one header defining makeBreakupModelType, found: %s" % defs)
    def_h = os.path.basename(defs[0])

    text = ("// GENERATED by liblienSpray/generate.py - registers safeKHRT and lienKHRT\n"
            "// for the cloud type '%s', the same way %s\n"
            "// registers ReitzKHRT in OpenFOAM.\n\n" % (cloud_type, os.path.basename(reg_h))
            + "\n".join(includes) + "\n"
            '#include "%s"\n#include "safeKHRT.H"\n#include "lienKHRT.H"\n\n'
            "makeBreakupModelType(safeKHRT, %s);\n"
            "makeBreakupModelType(lienKHRT, %s);\n" % (def_h, cloud_type, cloud_type))
    write(os.path.join(BREAKUP_DIR, "makeLienBreakupModels.C"), text)
    return cloud_type, includes


# --------------------------------------------------------------------------- #
# evaporation models liquidEvaporationBoilPc and spaldingEvaporation
# --------------------------------------------------------------------------- #

SPALDING = """
                // ---- liblienSpray: Spalding mass transfer number ----
                // Lien et al. 2024 Eqs. (13)-(14); Knudsen et al. 2015 Eqs. (22)-(24):
                //   mdot = pi d Sh rho_f D ln(1 + B_M),  B_M = (Ys - Yc)/(1 - Ys)
                // Ys: fuel mass fraction at the drop surface (Raoult, drop temperature);
                // rho_f: gas density at Ts with the composition of the 1/3 rule.
                const scalar Xs = min(X[lid]*pSat/pc, 0.999);

                const scalar Wv = liquids_.properties()[lid].W();
                scalar Wc = 0;
                forAll(XcMix, j)
                {
                    Wc += XcMix[j]*this->owner().composition().carrier().WiValue(j);
                }
                // mean molar mass of the gas without this vapour
                const scalar Wg =
                    Xc < 0.999 ? (Wc - Xc*Wv)/(1.0 - Xc) : Wv;

                const scalar Yc = Xc*Wv/Wc;
                const scalar Ys = Xs*Wv/(Xs*Wv + (1.0 - Xs)*Wg);
                const scalar BM = (Ys - Yc)/max(small, 1.0 - Ys);

                if (BM > 0)
                {
                    const scalar Yf = (2.0*Ys + Yc)/3.0;
                    const scalar rhof = pc/(RR*Ts*(Yf/Wv + (1.0 - Yf)/Wg));

                    // mass transfer [kg]
                    dMassPC[lid] += pi*d*Sh*Dab*rhof*log(1.0 + BM)*dt;
                }
            """


def write_phase_change(H, C, cls, type_name, src_C, note):
    """write a renamed copy of LiquidEvaporationBoil"""
    if H.count('TypeName("liquidEvaporationBoil")') != 1:
        die("LiquidEvaporationBoil.H: TypeName not found")
    H = H.replace('TypeName("liquidEvaporationBoil")', 'TypeName("%s")' % type_name)
    H, C = H.replace("LiquidEvaporationBoil", cls), C.replace("LiquidEvaporationBoil", cls)
    banner = ("// GENERATED by liblienSpray/generate.py from\n//   %s\n"
              "// (OpenFOAM, GNU GPL v3). Do not edit: re-run generate.py.\n"
              "// %s\n" % (os.path.dirname(src_C), note))
    write(os.path.join(PHASE_DIR, cls + ".H"), banner + H)
    write(os.path.join(PHASE_DIR, cls + ".C"), banner + C)


def make_phase_change(lag_root, cloud_type, includes):
    src_H = find_one(lag_root, "LiquidEvaporationBoil.H")
    src_C = find_one(lag_root, "LiquidEvaporationBoil.C")
    H, C = read(src_H), read(src_C)

    # liquidEvaporationBoilPc: the stock model with only the pressure fix.
    # Both lines change together: D ~ 1/p and rhos ~ p, so D*rhos (drop at rest) stays
    # the same and only the Schmidt number, i.e. the moving-drop part of Sh, changes.
    stock_rhos = "scalar rhos = ps*liquids_.W(X)/(RR*Ts);"
    if C.count(stock_rhos) != 1 or C.count(".D(ps, Ts)") != 1:
        die("LiquidEvaporationBoil.C: rhos or D(ps, Ts) line differs from expected")
    write_phase_change(
        H,
        C.replace(stock_rhos, "scalar rhos = pc*liquids_.W(X)/(RR*Ts);")
         .replace(".D(ps, Ts)", ".D(pc, Ts)"),
        "LiquidEvaporationBoilPc", "liquidEvaporationBoilPc", src_C,
        "liquidEvaporationBoilPc = liquidEvaporationBoil + D and rhos at the cell pressure")

    # 1. diffusivity at the cell pressure, as stock LiquidEvaporation.C does.
    #    Stock Boil uses D(ps, Ts), ps = vapour pressure: harmless in D*rhos, but Sc
    #    comes out pc/ps too small, so Sh is too low for a moving drop.
    if C.count(".D(ps, Ts)") != 1:
        die("LiquidEvaporationBoil.C: expected one '.D(ps, Ts)'")
    C = C.replace(".D(ps, Ts)", ".D(pc, Ts)")

    # 2. evaporation branch: Spalding instead of the mole-fraction form
    a = C.find("// surface molar fraction - Raoult's Law")
    if a < 0 or C.find("// surface molar fraction", a + 1) >= 0:
        die("LiquidEvaporationBoil.C: evaporation branch not found")
    b = C.rfind("{", 0, a)
    e = match_close(C, b, "{", "}")
    if "Dab*rhos*log(1.0 + Xr)" not in C[b:e]:
        die("LiquidEvaporationBoil.C: evaporation branch differs from expected")
    C = C[:b + 1] + SPALDING + C[e:]

    # 3. rhos is only used in the replaced branch
    C, n = re.subn(r"\n[ \t]*// vapour density at droplet surface[^\n]*\n[ \t]*scalar rhos = [^;]*;\n",
                   "\n", C)
    if n != 1 or re.search(r"\brhos\b", C):
        die("LiquidEvaporationBoil.C: rhos definition differs from expected")

    write_phase_change(
        H, C, "SpaldingEvaporation", "spaldingEvaporation", src_C,
        "spaldingEvaporation = liquidEvaporationBoil + Spalding B_M + D at cell pressure")

    classes = ("LiquidEvaporationBoilPc", "SpaldingEvaporation")
    write(os.path.join(PHASE_DIR, "makeLienPhaseChangeModels.C"),
          "// GENERATED by liblienSpray/generate.py - registers the evaporation models\n\n"
          + "\n".join(includes)
          + '\n#include "PhaseChangeModel.H"\n'
          + "".join('#include "%s.H"\n' % c for c in classes) + "\n"
          + "".join("makePhaseChangeModelType(%s, %s);\n" % (c, cloud_type) for c in classes))


# --------------------------------------------------------------------------- #
# LES model dynamicLagrangianSI (dynamicLagrangian with flm, fmm in m^4/s^4)
# --------------------------------------------------------------------------- #

def lib_root(path):
    """folder above path that holds Make/files (the library it belongs to)"""
    d = os.path.dirname(path)
    while not os.path.isfile(os.path.join(d, "Make", "files")):
        nd = os.path.dirname(d)
        if nd == d:
            die("no Make/files above %s" % path)
        d = nd
    return d


def lib_info(src_root, d):
    """(-I tokens, library name) of the OpenFOAM library in folder d"""
    files_txt = read(os.path.join(d, "Make", "files"))
    m = re.search(r"LIB\s*=\s*\S*/lib(\w+)", files_txt)
    if not m:
        die("could not read the library name from %s/Make/files" % d)
    opts = read(os.path.join(d, "Make", "options"))
    m2 = re.search(r"EXE_INC\s*=(.*?)(?:\n\s*\n|\n(?=\w)|\Z)", opts, re.S)
    tokens = []
    if m2:
        tokens = [t for t in m2.group(1).replace("\\\n", " ").split()
                  if t != "\\" and (not t.startswith("-I") or "$(" in t)]
    tokens.append("-I$(LIB_SRC)/%s/lnInclude" % os.path.relpath(d, src_root))
    return tokens, m.group(1)


def patch_field_dims(C, field):
    """in the constructor, the initialiser 'field_ ( IOobject(...), mesh, dimless )'
    gets dimensions m^4/s^4 instead of dimless"""
    m = re.search(r"\b%s_\s*\(" % field, C)
    if not m:
        die("dynamicLagrangian.C: initialiser of %s_ not found" % field)
    a = m.end() - 1
    b = match_close(C, a, "(", ")")
    block = C[a:b + 1]
    if "IOobject" not in block or "MUST_READ" not in block:
        die("dynamicLagrangian.C: %s_ initialiser does not read a field:\n%s" % (field, block))
    if "pow4(dimensions::velocity)" in block:
        return C    # already fixed upstream (bug 4456, OpenFOAM-14 commit 3a7f48912)
    n = len(re.findall(r"\bdimless\b", block))
    if n != 1:
        die("dynamicLagrangian.C: expected one 'dimless' in the %s_ initialiser, found %d:\n%s"
            % (field, n, block))
    block = re.sub(r"\bdimless\b", "sqr(sqr(dimVelocity))", block)
    return C[:a] + block + C[b + 1:]


def make_les_model(src):
    mt_root = os.path.join(src, "MomentumTransportModels")
    dl_H = find_one(mt_root, "dynamicLagrangian.H")
    dl_C = find_one(mt_root, "dynamicLagrangian.C")
    H, C = read(dl_H), read(dl_C)
    C = patch_field_dims(C, "flm")
    C = patch_field_dims(C, "fmm")
    cls = "dynamicLagrangianSI"
    H = re.sub(r"\bdynamicLagrangian\b", cls, H).replace("dynamicLagrangian_H", cls + "_H")
    C = re.sub(r"\bdynamicLagrangian\b", cls, C)
    H = H.replace('"dynamicLagrangian.C"', '"%s.C"' % cls)
    C = C.replace('"dynamicLagrangian.H"', '"%s.H"' % cls)
    if 'TypeName("%s")' % cls not in H:
        die("dynamicLagrangian.H: TypeName(\"dynamicLagrangian\") not found")
    banner = ("// GENERATED by liblienSpray/generate.py from\n"
              "//   %s\n"
              "// (OpenFOAM, GNU GPL v3). Do not edit: re-run generate.py.\n"
              "// dynamicLagrangianSI = dynamicLagrangian with flm and fmm read in m^4/s^4\n"
              "// (stock v14: dimless, so the flm equation fails the dimension check).\n"
              % os.path.dirname(dl_C))
    write(os.path.join(LES_DIR, cls + ".H"), banner + H)
    write(os.path.join(LES_DIR, cls + ".C"), banner + C)

    # registration: copy how v14 registers the stock dynamicLagrangian for
    # compressible flow (its #include lines + the macro it calls)
    regs = grep_files(mt_root, r"(?m)^\s*\w+\s*\(\s*dynamicLagrangian\s*\)\s*;?\s*$", exts=(".C",))
    def is_comp(p):
        r = os.path.relpath(p, mt_root).lower()
        return "compressible" in r and "incompressible" not in r and "phase" not in r
    comp = [p for p in regs if is_comp(p)]
    if len(comp) != 1:
        die("expected one compressible file registering dynamicLagrangian, found %s (all: %s)"
            % (comp, [os.path.relpath(p, mt_root) for p in regs]))
    reg_c = comp[0]
    reg_text = read(reg_c)
    macro = re.search(r"^\s*(\w+)\s*\(\s*dynamicLagrangian\s*\)\s*;?\s*$", reg_text, re.M).group(1)
    includes = [l.strip() for l in reg_text.splitlines() if l.strip().startswith("#include")]
    # a #define of the macro inside the .C itself is copied too
    local_def = ""
    md = re.search(r"^#define\s+%s\b(?:.*\\\n)*.*\n" % macro, reg_text, re.M)
    if md:
        local_def = md.group(0)
    else:
        defs = grep_files(src, r"#define\s+%s\b" % macro, exts=(".H",))
        if not defs:
            die("macro %s (used in %s) is not defined in any header" % (macro, reg_c))
        def_names = [os.path.basename(d) for d in defs]
        if not any(any(n in l for n in def_names) for l in includes):
            if len(defs) != 1:
                die("macro %s defined in several headers: %s" % (macro, defs))
            includes.append('#include "%s"' % def_names[0])
    print("  registration copied from %s: macro %s, %d includes"
          % (os.path.relpath(reg_c, src), macro, len(includes)))
    text = ("// GENERATED by liblienSpray/generate.py - registers dynamicLagrangianSI\n"
            "// for compressible flow, the same way\n//   %s\n"
            "// registers the stock dynamicLagrangian.\n\n"
            % os.path.relpath(reg_c, src)
            + "\n".join(includes) + "\n"
            + ("\n" + local_def if local_def else "")
            + '\n#include "%s.H"\n\n%s(%s);\n' % (cls, macro, cls))
    write(os.path.join(LES_DIR, "makeLienLESModels.C"), text)

    toks, libs = [], []
    for d in (lib_root(dl_C), lib_root(reg_c)):
        t, l = lib_info(src, d)
        toks += t
        libs.append(l)
    return toks, libs


# --------------------------------------------------------------------------- #
# Make/files and Make/options
# --------------------------------------------------------------------------- #

def make_build_files(src_root, clouds_h, extra_inc=(), extra_libs=()):
    # library that contains the clouds fvModel (liblagrangianParcel in v14)
    d = os.path.dirname(clouds_h)
    while not os.path.isfile(os.path.join(d, "Make", "files")):
        nd = os.path.dirname(d)
        if nd == d:
            die("no Make/files above %s" % clouds_h)
        d = nd
    files_txt = read(os.path.join(d, "Make", "files"))
    m = re.search(r"LIB\s*=\s*\S*/lib(\w+)", files_txt)
    if not m:
        die("could not read the library name from %s/Make/files" % d)
    libname = m.group(1)

    opts = read(os.path.join(d, "Make", "options"))
    m = re.search(r"EXE_INC\s*=(.*?)(?:\n\s*\n|\n(?=\w)|\Z)", opts, re.S)
    if not m:
        die("could not read EXE_INC from %s/Make/options" % d)
    tokens = [t for t in m.group(1).replace("\\\n", " ").split() if t != "\\"]
    rel = os.path.relpath(d, src_root)
    tokens = [t for t in tokens if not t.startswith("-I") or "$(" in t] \
        + ["-I$(LIB_SRC)/%s/lnInclude" % rel] + list(extra_inc) \
        + ["-Ibreakup", "-IphaseChange", "-Iles", "-ItimedClouds"]
    seen = set()
    tokens = [t for t in tokens if not (t in seen or seen.add(t))]
    libs = [libname] + [l for l in extra_libs if l != libname]

    options = ("# GENERATED by generate.py from %s/Make/options\n"
               "EXE_INC = \\\n    " % rel
               + " \\\n    ".join(tokens)
               + "\n\nLIB_LIBS = \\\n    " + " \\\n    ".join("-l" + l for l in libs) + "\n")
    files = ("breakup/makeLienBreakupModels.C\n"
             "phaseChange/makeLienPhaseChangeModels.C\n"
             "les/makeLienLESModels.C\n"
             "timedClouds/timedClouds.C\n\n"
             "LIB = $(FOAM_USER_LIBBIN)/liblienSpray\n")
    write(os.path.join(MAKE_DIR, "options"), options)
    write(os.path.join(MAKE_DIR, "files"), files)
    return libname


def check_clouds_h(clouds_h):
    t = read(clouds_h)
    ok = True
    if not re.search(r"virtual\s+void\s+correct\s*\(\s*\)\s*;", t):
        print("  WARNING: clouds.H has no 'virtual void correct();' - timedClouds may not compile")
        ok = False
    if not re.search(r"clouds\s*\(\s*const\s+word&\s*\w+\s*,\s*const\s+word&\s*\w+\s*,\s*"
                     r"const\s+fvMesh&\s*\w+\s*,\s*const\s+dictionary&", t):
        print("  WARNING: clouds constructor is not (word, word, fvMesh, dictionary) -"
              " adjust timedClouds.H/.C")
        ok = False
    return ok


def main():
    src = os.environ.get("FOAM_SRC")
    if not src or not os.path.isdir(src):
        die("FOAM_SRC is not set - source OpenFOAM-14/etc/bashrc first")
    print("generate.py: OpenFOAM source = %s (%s)" % (src, os.environ.get("WM_PROJECT_VERSION", "?")))
    lag = os.path.join(src, "lagrangian")

    khrt_H = find_one(lag, "ReitzKHRT.H")
    khrt_C = find_one(lag, "ReitzKHRT.C")
    make_model(khrt_H, khrt_C, "safeKHRT", CONSTANT,
               "safeKHRT = ReitzKHRT + zero-velocity guard (constants from cloudProperties)")
    make_model(khrt_H, khrt_C, "lienKHRT", NAGAOKA,
               "lienKHRT = ReitzKHRT + zero-velocity guard + Nagaoka-Kawamura B0/B1/CRT (Lien Eqs. 33-35)")
    cloud_type, includes = make_registration(lag)
    make_phase_change(lag, cloud_type, includes)

    clouds_h = [p for p in find_files(src, lambda p, f: f == "clouds.H")]
    if len(clouds_h) != 1:
        die("expected one clouds.H in %s, found %s" % (src, clouds_h))
    check_clouds_h(clouds_h[0])
    les_inc, les_libs = make_les_model(src)
    libname = make_build_files(src, clouds_h[0], les_inc, les_libs)
    print("generate.py: done (cloud type %s, links against lib%s). Next: wmake" % (cloud_type, libname))


if __name__ == "__main__":
    main()
