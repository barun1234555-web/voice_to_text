
import {
    CheckCircle2,
    Circle,
    LoaderCircle,
    AlertCircle,
    RefreshCw,
    Copy
} from "lucide-react";

const STAGES = [

    ["audio_extraction", "Audio extraction"],

    ["audio_chunking", "Audio chunking"],

    ["transcription", "Transcription"],

    ["translation", "English translation"],

    ["chunking", "Transcript chunking"],

    ["knowledge_extraction", "Knowledge extraction"],

    ["knowledge_consolidation", "Knowledge consolidation"],

    ["notes_generation", "Notes generation"],

    ["ppt_generation", "PowerPoint generation"],

    ["pdf_generation", "PDF generation"]
];


export default function ProcessingScreen({
    jobId,
    job,
    onResume,
    onRefresh,
    onReset,
    resuming,
    error
}) {

    const progress = job?.progress_percentage ?? 0;

    const failed = job?.status === "failed";


    return (

        <main className="max-w-3xl mx-auto px-5 py-10">

            <div className="bg-white rounded-2xl border border-slate-200 p-6 md:p-8 shadow-sm">

                <div className="flex items-center gap-4 mb-6">

                    {failed ? (

                        <AlertCircle
                            size={36}
                            className="text-red-500"
                        />

                    ) : (

                        <LoaderCircle
                            size={36}
                            className="animate-spin text-blue-600"
                        />

                    )}

                    <div>

                        <h2 className="text-2xl font-bold">

                            {failed
                                ? "Processing interrupted"
                                : "Processing your lecture"}

                        </h2>

                        <p className="text-sm text-slate-500 mt-1">

                            {failed
                                ? "Completed stages have been saved."
                                : "Your lecture is being converted into study material."}

                        </p>

                    </div>

                </div>


                <div className="flex justify-between mb-2">

                    <span className="text-sm text-slate-500">
                        Overall progress
                    </span>

                    <span className="font-semibold text-blue-600">
                        {progress}%
                    </span>

                </div>


                <div
                    role="progressbar"
                    aria-valuenow={progress}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    className="h-3 bg-slate-100 rounded-full overflow-hidden"
                >

                    <div
                        className={`h-full rounded-full transition-all duration-500 ${
                            failed ? "bg-red-500" : "bg-blue-600"
                        }`}
                        style={{ width: `${progress}%` }}
                    />

                </div>


                <p className="text-xs text-slate-400 mt-2">

                    Progress represents completed stages,
                    not estimated remaining time.

                </p>


                <div className="mt-7 divide-y divide-slate-100">

                    {STAGES.map(([key, label]) => {

                        const status =
                            job?.stages?.[key] ?? "pending";

                        return (

                            <div
                                key={key}
                                className="flex items-center gap-3 py-4"
                            >

                                {status === "completed" ? (

                                    <CheckCircle2
                                        size={21}
                                        className="text-green-500"
                                    />

                                ) : status === "running" ? (

                                    <LoaderCircle
                                        size={21}
                                        className="text-blue-600 animate-spin"
                                    />

                                ) : status === "failed" ? (

                                    <AlertCircle
                                        size={21}
                                        className="text-red-500"
                                    />

                                ) : (

                                    <Circle
                                        size={21}
                                        className="text-slate-300"
                                    />

                                )}

                                <span className="flex-1 text-sm font-medium">
                                    {label}
                                </span>

                                <span className={`text-xs capitalize ${
                                    status === "completed"
                                        ? "text-green-600"
                                        : status === "failed"
                                            ? "text-red-600"
                                            : "text-slate-500"
                                }`}>
                                    {status}
                                </span>

                            </div>

                        );
                    })}

                </div>


                {(failed || error) && (

                    <div
                        role="alert"
                        className="bg-red-50 text-red-700 rounded-xl p-4 mt-5 text-sm"
                    >

                        {error || job?.error ||
                            "Lecture processing failed."}

                    </div>

                )}


                <div className="flex flex-wrap gap-3 mt-6">

                    <button
                        onClick={onRefresh}
                        disabled={resuming}
                        className="border border-slate-300 rounded-lg px-4 py-2 flex items-center gap-2 text-sm"
                    >

                        <RefreshCw size={16} />

                        Refresh Status

                    </button>


                    <button
                        onClick={onResume}
                        disabled={resuming}
                        className="bg-blue-600 text-white rounded-lg px-4 py-2 flex items-center gap-2 text-sm disabled:opacity-50"
                    >

                        {resuming ? (
                            <LoaderCircle
                                size={16}
                                className="animate-spin"
                            />
                        ) : (
                            <RefreshCw size={16} />
                        )}

                        {failed ? "Resume Processing" : "Recover Job"}

                    </button>


                    {failed && (

                        <button
                            onClick={onReset}
                            disabled={resuming}
                            className="text-slate-500 px-4 py-2 text-sm"
                        >

                            Return to Upload

                        </button>

                    )}

                </div>


                <div className="mt-7 bg-slate-50 p-3 rounded-lg">

                    <p className="text-xs text-slate-500 mb-2">
                        Job ID — keep this for recovery
                    </p>

                    <div className="flex items-center gap-2">

                        <code className="flex-1 break-all text-xs">
                            {jobId}
                        </code>

                        <button
                            aria-label="Copy job ID"
                            onClick={() =>
                                navigator.clipboard
                                    .writeText(jobId)
                                    .catch(() => {})
                            }
                        >
                            <Copy size={16} />
                        </button>

                    </div>

                </div>

            </div>

        </main>
    );
}
