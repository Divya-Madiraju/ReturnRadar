import { BrowserRouter, Route, Routes } from "react-router-dom";

function ShellPlaceholder() {
  return (
    <main className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
      <div className="bg-white border border-slate-200 rounded-lg p-6 max-w-md w-full shadow-sm">
        <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
          ReturnRadar BI Platform
        </p>
        <h1 className="text-xl font-bold text-slate-900 mt-1">
          AI-Powered Return Intelligence
        </h1>
        <p className="text-sm text-slate-600 mt-2">
          Enterprise analytics, ML return prediction, root-cause diagnostics, and reverse
          logistics workspace initialized.
        </p>
      </div>
    </main>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="*" element={<ShellPlaceholder />} />
      </Routes>
    </BrowserRouter>
  );
}
