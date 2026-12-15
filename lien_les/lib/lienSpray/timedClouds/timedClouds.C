/*---------------------------------------------------------------------------*\
  liblienSpray -- BTP, ECN Spray G3 (OpenFOAM v14)
  See timedClouds.H for what is measured.
\*---------------------------------------------------------------------------*/

#include "timedClouds.H"
#include "parcelCloud.H"
#include "sprayCloud.H"
#include "PstreamReduceOps.H"
#include "OSspecific.H"
#include "addToRunTimeSelectionTable.H"

// * * * * * * * * * * * * * * Static Data Members * * * * * * * * * * * * * //

namespace Foam
{
namespace fv
{
    defineTypeNameAndDebug(timedClouds, 0);
    addToRunTimeSelectionTable(fvModel, timedClouds, dictionary);
}
}


// * * * * * * * * * * * * * Private Member Functions  * * * * * * * * * * * //

Foam::scalar Foam::fv::timedClouds::seconds
(
    const clockType::time_point& a,
    const clockType::time_point& b
)
{
    return std::chrono::duration<double>(b - a).count();
}


void Foam::fv::timedClouds::writeRow(const clockType::time_point& now)
{
    // Every rank must take part in the reductions below
    const scalar wallStep = seconds(stepStart_, now);
    const scalar wallStepMax = returnReduce(wallStep, maxOp<scalar>());

    const scalar cloudMax = returnReduce(cloudSec_, maxOp<scalar>());
    const scalar cloudMin = returnReduce(cloudSec_, minOp<scalar>());
    const scalar cloudMean =
        returnReduce(cloudSec_, sumOp<scalar>())/Pstream::nProcs();

    // Parcels on this rank, summed over all clouds registered on the mesh
    label nLocal = 0;
    const HashTable<const parcelCloud*> cloudTable =
        mesh().lookupClass<parcelCloud>();
    forAllConstIter(HashTable<const parcelCloud*>, cloudTable, iter)
    {
        nLocal += iter()->nParcels();
    }
    const label nTotal = returnReduce(nLocal, sumOp<label>());
    const label nMaxRank = returnReduce(nLocal, maxOp<label>());

    if (Pstream::master() && filePtr_.valid())
    {
        OFstream& os = filePtr_();
        os  << stepIndex_ << ','
            << stepTime_ << ','
            << stepDeltaT_ << ','
            << wallStepMax << ','
            << cloudMax << ','
            << cloudMean << ','
            << cloudMin << ','
            << wallStepMax - cloudMax << ','
            << nTotal << ','
            << nMaxRank << ','
            << (writeStep_ ? 1 : 0) << ','
            << seconds(runStart_, now) << endl;
    }
}


// * * * * * * * * * * * * * * * * Constructors  * * * * * * * * * * * * * * //

Foam::fv::timedClouds::timedClouds
(
    const word& sourceName,
    const word& modelType,
    const fvMesh& mesh,
    const dictionary& dict
)
:
    clouds(sourceName, modelType, mesh, dict),
    stepIndex_(-1),
    stepStart_(clockType::now()),
    runStart_(stepStart_),
    cloudSec_(0),
    stepTime_(0),
    stepDeltaT_(0),
    writeStep_(false),
    filePtr_(),
    seed_(dict.lookupOrDefault<label>("seed", 0))
{
    if (Pstream::master())
    {
        const Time& runTime = mesh.time();

        const fileName dir =
            runTime.rootPath()/runTime.globalCaseName()
           /"postProcessing"/sourceName/Foam::name(runTime.value());

        mkDir(dir);

        filePtr_.reset(new OFstream(dir/"timing.csv"));

        filePtr_()
            << "# timedClouds (liblienSpray): wall-clock seconds per time step,"
            << " nProcs = " << Pstream::nProcs() << nl
            << "timeIndex,time,deltaT,wallStep,cloudMax,cloudMean,cloudMin,"
            << "gasEst,nParcels,nParcelsMaxRank,writeStep,wallTotal" << endl;

        Info<< "timedClouds: writing per-step timing to "
            << dir/"timing.csv" << endl;
    }

    // Random seed: advance each spray cloud's generator by seed*1e6 samples
    // (same on every rank, so global draws stay in step)
    if (seed_ > 0)
    {
        const HashTable<const sprayCloud*> sprayTable =
            mesh.lookupClass<sprayCloud>();

        if (sprayTable.empty())
        {
            FatalErrorInFunction
                << "seed " << seed_ << " given but no sprayCloud is registered"
                << " on the mesh" << exit(FatalError);
        }

        const label nSkip = seed_*1000000;
        forAllConstIter(HashTable<const sprayCloud*>, sprayTable, iter)
        {
            randomGenerator& rndGen = iter()->rndGen();
            for (label i = 0; i < nSkip; i++)
            {
                rndGen.scalar01();
            }
            Info<< "timedClouds: seed " << seed_ << ": random stream of cloud "
                << iter.key() << " advanced by " << nSkip
                << " samples, next sample " << rndGen.scalar01()
                << endl;
        }
    }
}


// * * * * * * * * * * * * * * * * Destructor  * * * * * * * * * * * * * * * //

Foam::fv::timedClouds::~timedClouds()
{}


// * * * * * * * * * * * * * * * Member Functions  * * * * * * * * * * * * * //

void Foam::fv::timedClouds::correct()
{
    const Time& runTime = mesh().time();
    const label timeIndex = runTime.timeIndex();

    // correct() can be called more than once per step (PIMPLE outer loops);
    // the base class evolves the cloud only on the first call of a step.
    if (timeIndex != stepIndex_)
    {
        const clockType::time_point now = clockType::now();

        if (stepIndex_ >= 0)
        {
            writeRow(now);
        }

        stepIndex_ = timeIndex;
        stepStart_ = now;
        cloudSec_ = 0;
        stepTime_ = runTime.value();
        stepDeltaT_ = runTime.deltaTValue();
        writeStep_ = runTime.writeTime();
    }

    const clockType::time_point t0 = clockType::now();

    clouds::correct();

    cloudSec_ += seconds(t0, clockType::now());
}


// ************************************************************************* //
