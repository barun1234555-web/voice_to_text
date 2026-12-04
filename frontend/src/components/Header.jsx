
import { GraduationCap, Circle } from "lucide-react";

export default function Header({ connected }) {

    return (
        <header className="bg-white border-b border-slate-200">

            <div className="max-w-6xl mx-auto px-5 py-4 flex items-center justify-between">

                <div className="flex items-center gap-3">

                    <div className="bg-blue-600 text-white p-3 rounded-xl">
                        <GraduationCap size={26} />
                    </div>

                    <div>
                        <h1 className="text-xl font-bold">
                            LectureAI
                        </h1>

                        <p className="text-xs text-slate-500">
                            Turn lectures into knowledge
                        </p>
                    </div>

                </div>

                <div className="flex items-center gap-2 text-sm">

                    <Circle
                        size={10}
                        className={
                            connected
                                ? "fill-green-500 text-green-500"
                                : "fill-red-500 text-red-500"
                        }
                    />

                    <span className="text-slate-500">
                        {connected ? "Connected" : "Offline"}
                    </span>

                </div>

            </div>

        </header>
    );
}
