import React, { useState } from "react";
import {
  Upload,
  FileText,
  GitCompare,
  CheckCircle,
  XCircle,
  Loader,
  Download,
} from "lucide-react";

export default function DrawingComparisonApp() {
  const [fileA, setFileA] = useState(null);
  const [fileB, setFileB] = useState(null);
  const [extractionA, setExtractionA] = useState(null);
  const [extractionB, setExtractionB] = useState(null);
  const [diffResult, setDiffResult] = useState(null);
  const [loading, setLoading] = useState({ a: false, b: false, diff: false });
  const [error, setError] = useState(null);

  const API_URL = "http://localhost:8000";

  const downloadJSON = (data, filename) => {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const handleFileChange = (file, target) => {
    if (target === "A") {
      setFileA(file);
      setExtractionA(null);
    } else {
      setFileB(file);
      setExtractionB(null);
    }
    setDiffResult(null);
    setError(null);
  };

  const extractDrawing = async (file, target) => {
    if (!file) {
      setError(`Please select Drawing ${target} first`);
      return;
    }

    setLoading({ ...loading, [target.toLowerCase()]: true });
    setError(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch(`${API_URL}/extract`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        throw new Error(`Extraction failed: ${response.statusText}`);
      }

      const result = await response.json();

      if (target === "A") {
        setExtractionA(result);
      } else {
        setExtractionB(result);
      }
    } catch (err) {
      setError(`Error extracting Drawing ${target}: ${err.message}`);
    } finally {
      setLoading({ ...loading, [target.toLowerCase()]: false });
    }
  };

  const runDiff = async () => {
    if (!extractionA || !extractionB) {
      setError("Please extract both drawings first");
      return;
    }

    setLoading({ ...loading, diff: true });
    setError(null);

    try {
      const response = await fetch(`${API_URL}/diff`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          base_json: extractionA,
          revised_json: extractionB,
        }),
      });

      if (!response.ok) {
        throw new Error(`Diff failed: ${response.statusText}`);
      }

      const result = await response.json();
      setDiffResult(result);
    } catch (err) {
      setError(`Error running diff: ${err.message}`);
    } finally {
      setLoading({ ...loading, diff: false });
    }
  };

  const getChangeColor = (type) => {
    switch (type) {
      case "added":
        return "bg-green-100 text-green-800 border-green-300";
      case "removed":
        return "bg-red-100 text-red-800 border-red-300";
      case "modified":
        return "bg-orange-100 text-orange-800 border-orange-300";
      case "moved":
        return "bg-blue-100 text-blue-800 border-blue-300";
      default:
        return "bg-gray-100 text-gray-800 border-gray-300";
    }
  };

  const getChangeIcon = (type) => {
    switch (type) {
      case "added":
        return "➕";
      case "removed":
        return "➖";
      case "modified":
        return "🔄";
      case "moved":
        return "📍";
      default:
        return "•";
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 p-8">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="bg-white rounded-lg shadow-md p-6 mb-6">
          <h1 className="text-3xl font-bold text-gray-900 mb-2">
            Engineering Drawing Comparison
          </h1>
          <p className="text-gray-600">
            Upload two drawings, extract entities, and compare changes
          </p>
        </div>

        {/* Error Message */}
        {error && (
          <div className="bg-red-50 border-l-4 border-red-500 p-4 mb-6">
            <div className="flex items-center">
              <XCircle className="text-red-500 mr-2" size={20} />
              <p className="text-red-700">{error}</p>
            </div>
          </div>
        )}

        {/* Upload Section */}
        <div className="grid grid-cols-2 gap-6 mb-6">
          {/* Drawing A */}
          <div className="bg-white rounded-lg shadow-md p-6">
            <h2 className="text-xl font-semibold mb-4 flex items-center">
              <FileText className="mr-2 text-blue-600" size={24} />
              Drawing A (Base)
            </h2>

            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              onChange={(e) => handleFileChange(e.target.files[0], "A")}
              className="block w-full text-sm text-gray-500 mb-4
                file:mr-4 file:py-2 file:px-4
                file:rounded-md file:border-0
                file:text-sm file:font-semibold
                file:bg-blue-50 file:text-blue-700
                hover:file:bg-blue-100"
            />

            {fileA && (
              <div className="mb-4 p-3 bg-gray-50 rounded-md">
                <p className="text-sm text-gray-700">📄 {fileA.name}</p>
              </div>
            )}

            <button
              onClick={() => extractDrawing(fileA, "A")}
              disabled={!fileA || loading.a}
              className="w-full bg-blue-600 text-white py-2 px-4 rounded-md
                hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed
                flex items-center justify-center"
            >
              {loading.a ? (
                <>
                  <Loader className="animate-spin mr-2" size={20} />
                  Extracting...
                </>
              ) : (
                <>
                  <Upload className="mr-2" size={20} />
                  Extract Drawing A
                </>
              )}
            </button>

            {extractionA && (
              <div className="mt-4 p-4 bg-green-50 border border-green-200 rounded-md">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center">
                    <CheckCircle className="text-green-600 mr-2" size={20} />
                    <span className="font-semibold text-green-800">
                      Extraction Complete
                    </span>
                  </div>
                  <button
                    onClick={() => downloadJSON(extractionA, `drawing_a_extraction.json`)}
                    className="flex items-center text-sm text-blue-600 hover:text-blue-800"
                  >
                    <Download size={16} className="mr-1" />
                    Download JSON
                  </button>
                </div>
                <p className="text-sm text-gray-700">
                  Entities: {extractionA.entities?.length || 0}
                </p>
                <p className="text-sm text-gray-700">
                  Dimensions:{" "}
                  {extractionA.entities?.filter((e) => e.type === "dimension")
                    .length || 0}
                </p>
              </div>
            )}
          </div>

          {/* Drawing B */}
          <div className="bg-white rounded-lg shadow-md p-6">
            <h2 className="text-xl font-semibold mb-4 flex items-center">
              <FileText className="mr-2 text-green-600" size={24} />
              Drawing B (Revised)
            </h2>

            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              onChange={(e) => handleFileChange(e.target.files[0], "B")}
              className="block w-full text-sm text-gray-500 mb-4
                file:mr-4 file:py-2 file:px-4
                file:rounded-md file:border-0
                file:text-sm file:font-semibold
                file:bg-green-50 file:text-green-700
                hover:file:bg-green-100"
            />

            {fileB && (
              <div className="mb-4 p-3 bg-gray-50 rounded-md">
                <p className="text-sm text-gray-700">📄 {fileB.name}</p>
              </div>
            )}

            <button
              onClick={() => extractDrawing(fileB, "B")}
              disabled={!fileB || loading.b}
              className="w-full bg-green-600 text-white py-2 px-4 rounded-md
                hover:bg-green-700 disabled:bg-gray-300 disabled:cursor-not-allowed
                flex items-center justify-center"
            >
              {loading.b ? (
                <>
                  <Loader className="animate-spin mr-2" size={20} />
                  Extracting...
                </>
              ) : (
                <>
                  <Upload className="mr-2" size={20} />
                  Extract Drawing B
                </>
              )}
            </button>

            {extractionB && (
              <div className="mt-4 p-4 bg-green-50 border border-green-200 rounded-md">
                <div className="flex items-center justify-between mb-2">
                  <div className="flex items-center">
                    <CheckCircle className="text-green-600 mr-2" size={20} />
                    <span className="font-semibold text-green-800">
                      Extraction Complete
                    </span>
                  </div>
                  <button
                    onClick={() => downloadJSON(extractionB, `drawing_b_extraction.json`)}
                    className="flex items-center text-sm text-green-600 hover:text-green-800"
                  >
                    <Download size={16} className="mr-1" />
                    Download JSON
                  </button>
                </div>
                <p className="text-sm text-gray-700">
                  Entities: {extractionB.entities?.length || 0}
                </p>
                <p className="text-sm text-gray-700">
                  Dimensions:{" "}
                  {extractionB.entities?.filter((e) => e.type === "dimension")
                    .length || 0}
                </p>
              </div>
            )}
          </div>
        </div>

        {/* Run Diff Button */}
        <div className="bg-white rounded-lg shadow-md p-6 mb-6">
          <button
            onClick={runDiff}
            disabled={!extractionA || !extractionB || loading.diff}
            className="w-full bg-purple-600 text-white py-3 px-6 rounded-md
              hover:bg-purple-700 disabled:bg-gray-300 disabled:cursor-not-allowed
              flex items-center justify-center text-lg font-semibold"
          >
            {loading.diff ? (
              <>
                <Loader className="animate-spin mr-2" size={24} />
                Running Comparison...
              </>
            ) : (
              <>
                <GitCompare className="mr-2" size={24} />
                Run Diff Comparison
              </>
            )}
          </button>
        </div>

        {/* Diff Results */}
        {diffResult && (
          <div className="bg-white rounded-lg shadow-md p-6">
            <h2 className="text-2xl font-bold mb-4">Comparison Results</h2>

            {/* Summary */}
            <div className="grid grid-cols-4 gap-4 mb-6">
              <div className="bg-green-50 p-4 rounded-lg border border-green-200">
                <p className="text-3xl font-bold text-green-700">
                  {diffResult.summary?.added || 0}
                </p>
                <p className="text-sm text-gray-600">Added</p>
              </div>
              <div className="bg-red-50 p-4 rounded-lg border border-red-200">
                <p className="text-3xl font-bold text-red-700">
                  {diffResult.summary?.removed || 0}
                </p>
                <p className="text-sm text-gray-600">Removed</p>
              </div>
              <div className="bg-orange-50 p-4 rounded-lg border border-orange-200">
                <p className="text-3xl font-bold text-orange-700">
                  {diffResult.summary?.modified || 0}
                </p>
                <p className="text-sm text-gray-600">Modified</p>
              </div>
              <div className="bg-blue-50 p-4 rounded-lg border border-blue-200">
                <p className="text-3xl font-bold text-blue-700">
                  {diffResult.summary?.moved || 0}
                </p>
                <p className="text-sm text-gray-600">Moved</p>
              </div>
            </div>

            {/* Changes Table */}
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-gray-100">
                  <tr>
                    <th className="px-4 py-3 text-left">Type</th>
                    <th className="px-4 py-3 text-left">Before</th>
                    <th className="px-4 py-3 text-left">After</th>
                    <th className="px-4 py-3 text-left">Similarity</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {diffResult.changes?.map((change, idx) => (
                    <tr key={idx} className="hover:bg-gray-50">
                      <td className="px-4 py-3">
                        <span
                          className={`inline-block px-3 py-1 rounded-full text-xs font-semibold border ${getChangeColor(change.type)}`}
                        >
                          {getChangeIcon(change.type)}{" "}
                          {change.type.toUpperCase()}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        {change.before ? (
                          <div className="text-gray-700">
                            {change.before.text}
                            {change.before.numeric_value && (
                              <span className="text-xs text-gray-500 ml-2">
                                ({change.before.numeric_value}
                                {change.before.unit})
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="text-gray-400 italic">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {change.after ? (
                          <div className="text-gray-700">
                            {change.after.text}
                            {change.after.numeric_value && (
                              <span className="text-xs text-gray-500 ml-2">
                                ({change.after.numeric_value}
                                {change.after.unit})
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="text-gray-400 italic">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <span className="text-gray-600">
                          {(change.similarity * 100).toFixed(0)}%
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {diffResult.changes?.length === 0 && (
              <div className="text-center py-8 text-gray-500">
                <CheckCircle className="mx-auto mb-2" size={48} />
                <p className="text-lg">No changes detected between drawings!</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
