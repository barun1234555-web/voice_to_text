
import { useState } from "react";

import {
    CheckCircle2,
    FileText,
    Presentation,
    Download,
    BookOpen,
    Languages,
    Clock,
    Plus
} from "lucide-react";

import {
    getPdfUrl,
    getPptUrl
} from "../services/api";


function formatTimestamp(seconds) {

    const total = Math.max(
        0,
        Math.floor(Number(seconds) || 0)
    );

    const hours = Math.floor(total / 3600);

    const minutes = Math.floor((total % 3600) / 60);

    const remaining = total % 60;

    return [hours, minutes, remaining]
        .map(value => String(value).padStart(2, "0"))
        .join(":");
}


function TextSection({ title, content }) {

    if (!content) return null;

    return (

        <section className="mt-5">

            <h4 className="font-semibold text-slate-800 mb-2">
                {title}
            </h4>

            <p className="text-sm text-slate-600 leading-relaxed whitespace-pre-wrap">
                {content}
            </p>

        </section>

    );
}


function ListSection({ title, items, ordered = false }) {

    if (!items?.length) return null;

    const Tag = ordered ? "ol" : "ul";

    return (

        <section className="mt-5">

            <h4 className="font-semibold text-slate-800 mb-2">
                {title}
            </h4>

            <Tag className={`pl-5 space-y-2 text-sm text-slate-600 leading-relaxed ${
                ordered ? "list-decimal" : "list-disc"
            }`}>

                {items.map((item, index) => (

                    <li key={index} className="whitespace-pre-wrap">
                        {item}
                    </li>

                ))}

            </Tag>

        </section>

    );
}


export default function ResultsScreen({
    jobId,
    notes,
    transcript,
    onReset
}) {

    const [tab, setTab] = useState("notes");


    return (

        <main className="max-w-6xl mx-auto px-5 py-10">

            <div className="flex flex-wrap items-center justify-between gap-4 mb-8">

                <div className="flex items-center gap-3">

                    <CheckCircle2
                        size={36}
                        className="text-green-500"
                    />

                    <div>

                        <h2 className="text-xl font-semibold">
                            Your lecture notes are ready
                        </h2>

                        <p className="text-sm text-slate-500">
                            Processing completed successfully
                        </p>

                    </div>

                </div>


                <button
                    onClick={onReset}
                    className="flex items-center gap-2 bg-blue-600 text-white px-4 py-3 rounded-xl text-sm"
                >

                    <Plus size={18} />

                    New Lecture

                </button>

            </div>


            <h1 className="text-3xl md:text-4xl font-bold mb-6">
                {notes.lecture_title}
            </h1>


            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">

                {[
                    ["Topics", notes.total_topics],
                    ["Subtopics", notes.total_subtopics],
                    ["Slides", notes.total_content_slides],
                    ["Language", notes.language || "English"]
                ].map(([label, value]) => (

                    <div
                        key={label}
                        className="bg-white border border-slate-200 rounded-xl p-5"
                    >

                        <p className="text-sm text-slate-500">
                            {label}
                        </p>

                        <p className="text-2xl font-bold mt-2">
                            {value ?? "—"}
                        </p>

                    </div>

                ))}

            </div>


            <div className="grid md:grid-cols-2 gap-4 mb-8">

                <a
                    href={getPdfUrl(jobId)}
                    className="flex items-center gap-4 bg-white border border-slate-200 hover:border-blue-400 rounded-xl p-5"
                >

                    <FileText
                        size={36}
                        className="text-red-500"
                    />

                    <div className="flex-1">

                        <p className="font-semibold">
                            Lecture Notes
                        </p>

                        <p className="text-sm text-slate-500">
                            Download PDF document
                        </p>

                    </div>

                    <Download size={20} />

                </a>


                <a
                    href={getPptUrl(jobId)}
                    className="flex items-center gap-4 bg-white border border-slate-200 hover:border-blue-400 rounded-xl p-5"
                >

                    <Presentation
                        size={36}
                        className="text-orange-500"
                    />

                    <div className="flex-1">

                        <p className="font-semibold">
                            Lecture Slides
                        </p>

                        <p className="text-sm text-slate-500">
                            Download PowerPoint presentation
                        </p>

                    </div>

                    <Download size={20} />

                </a>

            </div>


            <div className="flex gap-2 border-b border-slate-200 mb-6">

                <button
                    onClick={() => setTab("notes")}
                    className={`flex items-center gap-2 px-5 py-3 border-b-2 ${
                        tab === "notes"
                            ? "border-blue-600 text-blue-600"
                            : "border-transparent text-slate-500"
                    }`}
                >

                    <BookOpen size={18} />

                    Study Notes

                </button>


                <button
                    onClick={() => setTab("transcript")}
                    className={`flex items-center gap-2 px-5 py-3 border-b-2 ${
                        tab === "transcript"
                            ? "border-blue-600 text-blue-600"
                            : "border-transparent text-slate-500"
                    }`}
                >

                    <Languages size={18} />

                    Transcript

                </button>

            </div>


            {tab === "notes" ? (

                <div className="space-y-6">

                    {notes.topics?.map((topic, topicIndex) => (

                        <article
                            key={topicIndex}
                            className="bg-white border border-slate-200 rounded-2xl p-6"
                        >

                            <p className="text-xs font-semibold text-blue-600 uppercase tracking-wide mb-2">
                                Topic {topicIndex + 1}
                            </p>

                            <h2 className="text-2xl font-bold">
                                {topic.topic}
                            </h2>


                            <TextSection
                                title="Overview"
                                content={topic.topic_overview}
                            />


                            {topic.subtopics?.map((subtopic, index) => (

                                <details
                                    key={index}
                                    className="border border-slate-200 rounded-xl mt-5"
                                >

                                    <summary className="cursor-pointer font-semibold p-4 bg-slate-50 rounded-xl">

                                        {topicIndex + 1}.{index + 1}
                                        {" "}
                                        {subtopic.title}

                                    </summary>


                                    <div className="p-5">

                                        <div className="flex items-center gap-2 text-xs text-slate-500">

                                            <Clock size={14} />

                                            {formatTimestamp(subtopic.start_seconds)}
                                            {" – "}
                                            {formatTimestamp(subtopic.end_seconds)}

                                        </div>


                                        <TextSection
                                            title="Definition"
                                            content={subtopic.definition}
                                        />

                                        <TextSection
                                            title="Detailed Explanation"
                                            content={subtopic.detailed_explanation}
                                        />

                                        <ListSection
                                            title="Key Points"
                                            items={subtopic.key_points}
                                        />

                                        <ListSection
                                            title="Examples"
                                            items={subtopic.examples}
                                        />


                                        {subtopic.formulas?.length > 0 && (

                                            <section className="mt-5">

                                                <h4 className="font-semibold mb-2">
                                                    Formulas
                                                </h4>

                                                {subtopic.formulas.map((formula, i) => (

                                                    <pre
                                                        key={i}
                                                        className="bg-slate-100 rounded-lg p-3 mb-2 text-sm whitespace-pre-wrap break-words"
                                                    >
                                                        {formula}
                                                    </pre>

                                                ))}

                                            </section>

                                        )}


                                        {subtopic.step_sequences?.map((steps, i) => (

                                            <ListSection
                                                key={i}
                                                title={`Procedure ${i + 1}`}
                                                items={steps}
                                                ordered
                                            />

                                        ))}


                                        <ListSection
                                            title="Advantages"
                                            items={subtopic.advantages}
                                        />

                                        <ListSection
                                            title="Disadvantages"
                                            items={subtopic.disadvantages}
                                        />

                                        <ListSection
                                            title="Revision Points"
                                            items={subtopic.revision_points}
                                        />

                                    </div>

                                </details>

                            ))}


                            <ListSection
                                title="Topic Summary"
                                items={topic.topic_summary}
                            />

                        </article>

                    ))}

                </div>

            ) : (

                <div className="bg-white border border-slate-200 rounded-2xl p-6">

                    <h2 className="text-xl font-semibold mb-5">
                        English Transcript
                    </h2>

                    {transcript?.segments?.map((segment, index) => (

                        <div
                            key={index}
                            className="flex flex-col sm:flex-row gap-3 border-b border-slate-100 py-4"
                        >

                            <span className="text-xs font-mono text-blue-600 sm:w-24 shrink-0">
                                {formatTimestamp(segment.start_seconds)}
                            </span>

                            <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-wrap">
                                {segment.text}
                            </p>

                        </div>

                    ))}

                </div>

            )}

        </main>

    );
}
