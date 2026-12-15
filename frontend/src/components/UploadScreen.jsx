
import { useState } from "react";

import {
  Play,
  UploadCloud,
  FileVideo,
  Sparkles,
  FileText,
  Presentation,
  Languages,
  LoaderCircle
} from "lucide-react";


export default function UploadScreen({
    onSubmit,
    submitting,
    connected
}) {

    const [source, setSource] = useState("youtube");

    const [url, setUrl] = useState("");

    const [file, setFile] = useState(null);

    const [permission, setPermission] = useState(false);

    const [error, setError] = useState("");

    const [dragging, setDragging] = useState(false);


    function selectFile(selectedFile) {

        if (!selectedFile) return;

        setError("");

        const allowed = [
            "mp4", "mkv", "webm", "mov",
            "avi", "mp3", "wav", "m4a",
            "aac", "flac", "ogg"
        ];

        const extension = selectedFile.name
            .split(".")
            .pop()
            .toLowerCase();

        if (!allowed.includes(extension)) {

            setError("Unsupported file format.");

            setFile(null);

            return;
        }

        if (selectedFile.size > 500 * 1024 * 1024) {

            setError("Maximum file size is 500 MiB.");

            setFile(null);

            return;
        }

        if (selectedFile.size === 0) {

            setError("The selected file is empty.");

            setFile(null);

            return;
        }

        setFile(selectedFile);
    }


    async function handleSubmit(event) {

        event.preventDefault();

        setError("");

        if (source === "youtube") {

            if (!url.trim()) {

                setError("Enter a Play URL.");

                return;
            }

            if (!permission) {

                setError(
                    "Please confirm permission to process this video."
                );

                return;
            }

        } else if (!file) {

            setError("Select a lecture file.");

            return;
        }

        try {

            await onSubmit({
                source,
                url: url.trim(),
                file,
                permission
            });

        } catch (error) {

            setError(error.message);
        }
    }


    return (

        <main className="max-w-3xl mx-auto px-5 py-12">

            <div className="text-center mb-10">

                <span className="inline-flex items-center gap-2 bg-blue-50 text-blue-700 px-4 py-2 rounded-full text-sm">

                    <Sparkles size={16} />

                    AI-powered lecture assistant

                </span>

                <h2 className="text-4xl md:text-5xl font-bold mt-5 tracking-tight">

                    Learn smarter,

                    <span className="text-blue-600">
                        {" "}not longer.
                    </span>

                </h2>

                <p className="text-slate-500 mt-4 leading-relaxed">

                    Transform lectures into detailed study notes,
                    English transcripts and PowerPoint presentations.

                </p>

            </div>


            <form
                onSubmit={handleSubmit}
                className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 md:p-8"
            >

                <div className="grid grid-cols-2 gap-2 bg-slate-100 rounded-xl p-1 mb-6">

                    <button
                        type="button"
                        disabled={submitting}
                        onClick={() => {
                            setSource("youtube");
                            setError("");
                        }}
                        className={`flex items-center justify-center gap-2 py-3 rounded-lg ${
                            source === "youtube"
                                ? "bg-white shadow-sm text-blue-600"
                                : "text-slate-500"
                        }`}
                    >

                        <Play size={20} />

                        Play URL

                    </button>

                    <button
                        type="button"
                        disabled={submitting}
                        onClick={() => {
                            setSource("file");
                            setError("");
                        }}
                        className={`flex items-center justify-center gap-2 py-3 rounded-lg ${
                            source === "file"
                                ? "bg-white shadow-sm text-blue-600"
                                : "text-slate-500"
                        }`}
                    >

                        <UploadCloud size={20} />

                        Upload File

                    </button>

                </div>


                {source === "youtube" ? (

                    <div className="space-y-4">

                        <label
                            htmlFor="Play-url"
                            className="block font-medium"
                        >
                            Play lecture URL
                        </label>

                        <input
                            id="Play-url"
                            type="url"
                            value={url}
                            disabled={submitting}
                            onChange={(event) =>
                                setUrl(event.target.value)
                            }
                            placeholder="https://www.Play.com/watch?v=..."
                            className="w-full border border-slate-300 rounded-xl px-4 py-3 focus:outline-none focus:ring-2 focus:ring-blue-500"
                        />

                        <label className="flex items-start gap-3 text-sm text-slate-600">

                            <input
                                type="checkbox"
                                checked={permission}
                                disabled={submitting}
                                onChange={(event) =>
                                    setPermission(event.target.checked)
                                }
                                className="mt-1 accent-blue-600"
                            />

                            I have permission to download and
                            process this video.

                        </label>

                        <p className="text-xs text-slate-400">

                            Maximum video duration depends on server configuration.
                            Live streams are not supported.

                        </p>

                    </div>

                ) : (

                    <div>

                        <label
                            onDragOver={(event) => {
                                event.preventDefault();
                                if (!submitting) setDragging(true);
                            }}
                            onDragLeave={() => setDragging(false)}
                            onDrop={(event) => {

                                event.preventDefault();

                                setDragging(false);

                                if (!submitting) {
                                    selectFile(event.dataTransfer.files[0]);
                                }
                            }}
                            className={`block border-2 border-dashed rounded-xl p-10 text-center cursor-pointer ${
                                dragging
                                    ? "border-blue-500 bg-blue-50"
                                    : "border-slate-300 hover:bg-slate-50"
                            }`}
                        >

                            <input
                                type="file"
                                disabled={submitting}
                                accept=".mp4,.mkv,.webm,.mov,.avi,.mp3,.wav,.m4a,.aac,.flac,.ogg"
                                className="sr-only"
                                onChange={(event) =>
                                    selectFile(event.target.files[0])
                                }
                            />

                            {file ? (

                                <>
                                    <FileVideo
                                        size={40}
                                        className="mx-auto text-blue-600 mb-4"
                                    />

                                    <p className="font-semibold break-all">
                                        {file.name}
                                    </p>

                                    <p className="text-sm text-slate-500 mt-2">
                                        {(file.size / 1024 / 1024).toFixed(2)} MiB
                                    </p>

                                    <p className="text-blue-600 text-sm mt-3">
                                        Click to change file
                                    </p>
                                </>

                            ) : (

                                <>
                                    <UploadCloud
                                        size={44}
                                        className="mx-auto text-slate-400 mb-4"
                                    />

                                    <p className="font-semibold">
                                        Drag and drop your lecture
                                    </p>

                                    <p className="text-blue-600 text-sm mt-2">
                                        or browse files
                                    </p>

                                    <p className="text-xs text-slate-400 mt-4">
                                        Audio and video files · Up to 500 MiB
                                    </p>
                                </>

                            )}

                        </label>

                    </div>

                )}


                {error && (

                    <div
                        role="alert"
                        className="mt-4 bg-red-50 text-red-700 p-3 rounded-lg text-sm"
                    >
                        {error}
                    </div>

                )}


                <button
                    type="submit"
                    disabled={submitting || !connected}
                    className="w-full mt-6 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-semibold rounded-xl py-4 flex items-center justify-center gap-2"
                >

                    {submitting ? (

                        <>
                            <LoaderCircle
                                size={20}
                                className="animate-spin"
                            />

                            {source === "youtube"
                                ? "Downloading Play audio..."
                                : "Uploading lecture..."}
                        </>

                    ) : (

                        <>
                            <Sparkles size={20} />

                            Generate Lecture Notes
                        </>

                    )}

                </button>

            </form>


            <div className="grid grid-cols-3 gap-4 mt-10 text-center">

                {[
                    [FileText, "Detailed Notes"],
                    [Presentation, "PowerPoint"],
                    [Languages, "English Transcript"]
                ].map(([Icon, title]) => (

                    <div key={title}>

                        <Icon
                            size={26}
                            className="mx-auto text-blue-600 mb-3"
                        />

                        <p className="text-sm font-medium text-slate-600">
                            {title}
                        </p>

                    </div>

                ))}

            </div>

        </main>
    );
}
