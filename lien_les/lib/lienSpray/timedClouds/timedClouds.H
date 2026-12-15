/*---------------------------------------------------------------------------*\
  liblienSpray -- BTP, ECN Spray G3 (OpenFOAM v14)

Class
    Foam::fv::timedClouds

Description
    Drop-in replacement for the stock "clouds" fvModel that does exactly the
    same work, but measures wall-clock time around the Lagrangian cloud update
    and writes one CSV row per time step:

        postProcessing/<modelName>/<startTime>/timing.csv

    Columns
        timeIndex        solver time-step index
        time, deltaT     simulated time and time step [s]
        wallStep         wall-clock time of the whole step, slowest rank [s]
        cloudMax/Mean/Min  wall-clock time inside the cloud update, max / mean /
                         min over MPI ranks [s] (includes time a rank waits for
                         others inside the cloud's parallel transfers)
        gasEst           wallStep - cloudMax: everything else (gas solve, I/O)
        nParcels         parcels in the domain (all ranks) at the end of the step
        nParcelsMaxRank  parcels on the most loaded rank
        writeStep        1 if fields were written at the end of this step
        wallTotal        wall-clock time since the model was constructed [s]

    The last time step of a run is not written (its row would be completed by
    the next step).

Usage
    constant/fvModels:

    clouds
    {
        type    timedClouds;
        libs    ("liblagrangianParcel.so" "liblienSpray.so");
    }

    All keywords of the stock clouds fvModel are accepted unchanged.

    Optional: seed N (default 0 = stock behaviour). v14 seeds every cloud's
    random generator with 0 (MomentumCloud.C), so repeat runs are identical.
    With N > 0 the cloud generator is advanced by N*1000000 samples once, right
    after construction, so injection directions and positions (ConeInjection
    beta, frac) differ between seeds. The size distribution has its own
    generator, seeded when the cloud is built, so the sequence of drop sizes
    is the same for every seed (they land on other directions).

        clouds { type timedClouds; libs (...); seed 2; }

\*---------------------------------------------------------------------------*/

#ifndef timedClouds_H
#define timedClouds_H

#include "clouds.H"
#include "OFstream.H"
#include <chrono>

// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

namespace Foam
{
namespace fv
{

class timedClouds
:
    public clouds
{
    // Private Types

        typedef std::chrono::steady_clock clockType;


    // Private Data

        //- Time index of the step being timed (-1 before the first step)
        label stepIndex_;

        //- Wall-clock time at the start of the current step
        clockType::time_point stepStart_;

        //- Wall-clock time at construction
        clockType::time_point runStart_;

        //- Seconds spent in the cloud update during the current step
        scalar cloudSec_;

        //- Simulated time, time step and write flag of the current step
        scalar stepTime_;
        scalar stepDeltaT_;
        bool writeStep_;

        //- Output file (master only)
        autoPtr<OFstream> filePtr_;

        //- Random seed offset (0 = stock)
        const label seed_;


    // Private Member Functions

        //- Seconds between two time points
        static scalar seconds
        (
            const clockType::time_point& a,
            const clockType::time_point& b
        );

        //- Reduce over ranks and write the row of the step just finished
        void writeRow(const clockType::time_point& now);


public:

    //- Runtime type information
    TypeName("timedClouds");


    // Constructors

        //- Construct from explicit source name and mesh
        timedClouds
        (
            const word& sourceName,
            const word& modelType,
            const fvMesh& mesh,
            const dictionary& dict
        );

        //- Disallow default bitwise copy construction
        timedClouds(const timedClouds&) = delete;


    //- Destructor
    virtual ~timedClouds();


    // Member Functions

        //- Solve the Lagrangian clouds (timed) and update the sources
        virtual void correct();


    // Member Operators

        //- Disallow default bitwise assignment
        void operator=(const timedClouds&) = delete;
};


// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

} // End namespace fv
} // End namespace Foam

// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //

#endif

// ************************************************************************* //
