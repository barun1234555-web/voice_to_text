
import { useEffect, useState } from "react";

import {
    LoaderCircle,
    AlertCircle
} from "lucide-react";

import Header from "./components/Header";

import UploadScreen from "./components/UploadScreen";

import ProcessingScreen from "./components/ProcessingScreen";

import ResultsScreen from "./components/ResultsScreen";

import {

    checkHealth,

    uploadLecture,

    submitYouTubeLecture,

    getJobStatus,

    resumeJob,

    getNotes,

    getTranscript

} from "./services/api";


const STORAGE_KEY = "lectureai_current_job";


export default function App() {

    const [connected, setConnected] = useState(false);

    const [submitting, setSubmitting] = useState(false);

    const [resuming, setResuming] = useState(false);

    const [jobId, setJobId] = useState(() => {

        return localStorage.getItem(STORAGE_KEY);

    });

    const [job, setJob] = useState(null);

    const [notes, setNotes] = useState(null);

    const [transcript, setTranscript] = useState(null);

    const [error, setError] = useState("");

    const [pollVersion, setPollVersion] = useState(0);

    const [recoverId, setRecoverId] = useState("");

    const [loadingResults, setLoadingResults] = useState(false);


    // -----------------------------------
    // Backend health check
    // -----------------------------------

    useEffect(() => {

        let cancelled = false;

        async function verifyBackend() {

            try {

                const data = await checkHealth();

                if (!cancelled) {

                    setConnected(
                        data.status === "healthy"
                    );
                }

            } catch {

                if (!cancelled) {
                    setConnected(false);
                }
            }
        }

        verifyBackend();

        const interval = setInterval(
            verifyBackend,
            10000
        );

        return () => {

            cancelled = true;

            clearInterval(interval);
        };

    }, []);


    // -----------------------------------
    // Poll job status
    // -----------------------------------

    useEffect(() => {

        if (!jobId) return;

        let cancelled = false;

        let timer;

        async function poll() {

            let continuePolling = true;

            try {

                const status = await getJobStatus(jobId);

                if (cancelled) return;

                setJob(status);

                setError("");

                if (status.status === "completed") {

                    continuePolling = false;

                    setLoadingResults(true);

                    try {

                        const [notesData, transcriptData] =
                            await Promise.all([

                                getNotes(jobId),

                                getTranscript(jobId)

                            ]);

                        if (cancelled) return;

                        setNotes(notesData);

                        setTranscript(transcriptData);

                    } catch (error) {

                        if (!cancelled) {

                            setError(
                                `Could not load results: ${error.message}`
                            );
                        }

                    } finally {

                        if (!cancelled) {
                            setLoadingResults(false);
                        }
                    }

                } else if (status.status === "failed") {

                    continuePolling = false;
                }

            } catch (error) {

                if (!cancelled) {

                    setError(
                        `Could not retrieve job status: ${error.message}`
                    );
                }

            } finally {

                if (!cancelled && continuePolling) {

                    timer = setTimeout(poll, 3000);
                }
            }
        }

        poll();

        return () => {

            cancelled = true;

            clearTimeout(timer);
        };

    }, [jobId, pollVersion]);


    // -----------------------------------
    // Submit lecture
    // -----------------------------------

    async function handleSubmit({
        source,
        url,
        file,
        permission
    }) {

        setSubmitting(true);

        setError("");

        try {

            const result = source === "youtube"

                ? await submitYouTubeLecture(
                    url,
                    permission
                )

                : await uploadLecture(file);


            localStorage.setItem(
                STORAGE_KEY,
                result.job_id
            );

            setJob(null);

            setNotes(null);

            setTranscript(null);

            setJobId(result.job_id);

        } finally {

            setSubmitting(false);
        }
    }


    // -----------------------------------
    // Resume existing job
    // -----------------------------------

    async function handleResume() {

        setResuming(true);

        setError("");

        try {

            await resumeJob(jobId);

            setJob(previous => ({

                ...previous,

                status: "pending",

                error: null

            }));

            setPollVersion(value => value + 1);

        } catch (error) {

            setError(error.message);

        } finally {

            setResuming(false);
        }
    }


    // -----------------------------------
    // Recover job using its ID
    // -----------------------------------

    async function handleRecover(event) {

        event.preventDefault();

        setError("");

        const id = recoverId.trim();

        if (!/^[a-f0-9]{32}$/.test(id)) {

            setError("Enter a valid 32-character job ID.");

            return;
        }

        setSubmitting(true);

        try {

            const status = await getJobStatus(id);

            localStorage.setItem(STORAGE_KEY, id);

            setJob(status);

            setJobId(id);

        } catch (error) {

            setError(error.message);

        } finally {

            setSubmitting(false);
        }
    }


    // -----------------------------------
    // Return to upload screen
    // -----------------------------------

    function handleReset() {

        localStorage.removeItem(STORAGE_KEY);

        setJobId(null);

        setJob(null);

        setNotes(null);

        setTranscript(null);

        setError("");

        setRecoverId("");

        setLoadingResults(false);
    }


    // -----------------------------------
    // Render application
    // -----------------------------------

    return (

        <div className="min-h-screen bg-slate-50">

            <Header connected={connected} />


            {!jobId ? (

                <>

                    <UploadScreen

                        onSubmit={handleSubmit}

                        submitting={submitting}

                        connected={connected}

                    />


                    <form
                        onSubmit={handleRecover}
                        className="max-w-3xl mx-auto px-5 pb-10"
                    >

                        <div className="border border-slate-200 bg-white rounded-xl p-5">

                            <h3 className="font-semibold">
                                Recover an existing lecture
                            </h3>

                            <p className="text-sm text-slate-500 mt-1">
                                Enter a previously saved job ID.
                            </p>

                            <div className="flex flex-col sm:flex-row gap-3 mt-4">

                                <input
                                    value={recoverId}
                                    onChange={(event) =>
                                        setRecoverId(event.target.value)
                                    }
                                    placeholder="Job ID"
                                    aria-label="Existing job ID"
                                    className="flex-1 min-w-0 border border-slate-300 rounded-lg px-3 py-2 text-sm"
                                />

                                <button
                                    disabled={submitting || !connected}
                                    className="bg-slate-800 text-white rounded-lg px-4 py-2 text-sm disabled:opacity-50"
                                >

                                    Recover Job

                                </button>

                            </div>

                            {error && (

                                <p role="alert" className="text-sm text-red-600 mt-3">
                                    {error}
                                </p>

                            )}

                        </div>

                    </form>

                </>

            ) : loadingResults ? (

                <div className="py-24 text-center">

                    <LoaderCircle
                        size={36}
                        className="mx-auto animate-spin text-blue-600"
                    />

                    <p className="mt-4 text-slate-600">
                        Loading your lecture notes...
                    </p>

                </div>

            ) : notes && transcript ? (

                <ResultsScreen

                    jobId={jobId}

                    notes={notes}

                    transcript={transcript}

                    onReset={handleReset}

                />

            ) : job?.status === "completed" ? (

                <div className="max-w-xl mx-auto p-8 mt-10 bg-white rounded-xl border border-slate-200">

                    <AlertCircle className="text-red-500 mb-3" />

                    <p>{error || "Results are unavailable."}</p>

                    <button
                        onClick={() =>
                            setPollVersion(value => value + 1)
                        }
                        className="mt-4 bg-blue-600 text-white px-4 py-2 rounded-lg"
                    >
                        Retry Loading Results
                    </button>

                    <button
                        onClick={handleReset}
                        className="mt-4 ml-3 text-slate-600"
                    >
                        Return to Upload
                    </button>

                </div>

            ) : (

                <>

                    <ProcessingScreen

                        jobId={jobId}

                        job={job}

                        onResume={handleResume}

                        onRefresh={() =>
                            setPollVersion(value => value + 1)
                        }

                        onReset={handleReset}

                        resuming={resuming}

                        error={error}

                    />

                    {!job && error && (

                        <div className="text-center pb-6">

                            <button
                                onClick={handleReset}
                                className="text-blue-600 text-sm"
                            >
                                Forget saved job and return to upload
                            </button>

                        </div>

                    )}

                </>

            )}


            <footer className="text-center text-xs text-slate-400 py-6">

                LectureAI · AI-generated study material.
                Verify important information against the original lecture.

            </footer>

        </div>

    );
}

// import { useState } from 'react'
// import heroImg from './assets/hero.png'
// import reactLogo from './assets/react.svg'
// import viteLogo from './assets/vite.svg'
// import './App.css'

// function App() {
//   const [count, setCount] = useState(0)

//   return (
//     <>
//       <section id="center">
//         <div className="hero">
//           <img src={heroImg} className="base" width="170" height="179" alt="" />
//           <img src={reactLogo} className="framework" alt="React logo" />
//           <img src={viteLogo} className="vite" alt="Vite logo" />
//         </div>
//         <div>
//           <h1>Get started</h1>
//           <p>
//             Edit <code>src/App.jsx</code> and save to test <code>HMR</code>
//           </p>
//         </div>
//         <button
//           type="button"
//           className="counter"
//           onClick={() => setCount((count) => count + 1)}
//         >
//           Count is {count}
//         </button>
//       </section>

//       <div className="ticks"></div>

//       <section id="next-steps">
//         <div id="docs">
//           <svg className="icon" role="presentation" aria-hidden="true">
//             <use href="/icons.svg#documentation-icon"></use>
//           </svg>
//           <h2>Documentation</h2>
//           <p>Your questions, answered</p>
//           <ul>
//             <li>
//               <a href="https://vite.dev/" target="_blank">
//                 <img className="logo" src={viteLogo} alt="" />
//                 Explore Vite
//               </a>
//             </li>
//             <li>
//               <a href="https://react.dev/" target="_blank">
//                 <img className="button-icon" src={reactLogo} alt="" />
//                 Learn more
//               </a>
//             </li>
//           </ul>
//         </div>
//         <div id="social">
//           <svg className="icon" role="presentation" aria-hidden="true">
//             <use href="/icons.svg#social-icon"></use>
//           </svg>
//           <h2>Connect with us</h2>
//           <p>Join the Vite community</p>
//           <ul>
//             <li>
//               <a href="https://github.com/vitejs/vite" target="_blank">
//                 <svg
//                   className="button-icon"
//                   role="presentation"
//                   aria-hidden="true"
//                 >
//                   <use href="/icons.svg#github-icon"></use>
//                 </svg>
//                 GitHub
//               </a>
//             </li>
//             <li>
//               <a href="https://chat.vite.dev/" target="_blank">
//                 <svg
//                   className="button-icon"
//                   role="presentation"
//                   aria-hidden="true"
//                 >
//                   <use href="/icons.svg#discord-icon"></use>
//                 </svg>
//                 Discord
//               </a>
//             </li>
//             <li>
//               <a href="https://x.com/vite_js" target="_blank">
//                 <svg
//                   className="button-icon"
//                   role="presentation"
//                   aria-hidden="true"
//                 >
//                   <use href="/icons.svg#x-icon"></use>
//                 </svg>
//                 X.com
//               </a>
//             </li>
//             <li>
//               <a href="https://bsky.app/profile/vite.dev" target="_blank">
//                 <svg
//                   className="button-icon"
//                   role="presentation"
//                   aria-hidden="true"
//                 >
//                   <use href="/icons.svg#bluesky-icon"></use>
//                 </svg>
//                 Bluesky
//               </a>
//             </li>
//           </ul>
//         </div>
//       </section>

//       <div className="ticks"></div>
//       <section id="spacer"></section>
//     </>
//   )
// }

// export default App
