import React, { useState, useCallback, useRef } from "react";

export default function FashionAnalyzer() {
  const [imageURL, setImageURL] = useState("");
  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const isRequestPending = useRef(false); // Prevent duplicate requests

  const validateURL = (url) => {
    // Allow any http(s) URL
    return /^https?:\/\/.+$/i.test(url);
  };

  const handleAnalyze = useCallback(async () => {
    if (isRequestPending.current) {
      console.log("Request already in progress, skipping...");
      return;
    }

    if (!validateURL(imageURL)) {
      setError("Please enter a valid URL starting with http:// or https://");
      return;
    }

    console.log("Initiating analysis for URL:", imageURL);
    setLoading(true);
    setAnalysis(null);
    setError(null);
    isRequestPending.current = true;

    try {
      console.log("Sending POST request to /api/analyze-image");
      const res = await fetch("http://localhost:5000/api/analyze-image", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ image_url: imageURL }),
      });
      console.log("Fetch response status:", res.status);

      if (!res.ok) {
        throw new Error(`HTTP error! status: ${res.status}`);
      }
      const data = await res.json();
      console.log("Fetch response data:", data);

      if (data.status === "FAIL") {
        throw new Error(data.error);
      }
      setAnalysis(data);
    } catch (err) {
      setError(err.message);
      console.error("Error during fetch:", err);
    } finally {
      setLoading(false);
      isRequestPending.current = false;
    }
  }, [imageURL]);

  const handleReset = () => {
    setImageURL("");
    setAnalysis(null);
    setError(null);
  };

  return (
    <div className="min-h-screen bg-gray-50 px-4 py-8">
      <div className="max-w-4xl mx-auto text-center">
        <h1 className="text-3xl font-bold text-gray-800 mb-6">Fashion Image Analyzer</h1>
        <div className="flex flex-col md:flex-row gap-4 justify-center items-center mb-6">
          <input
            type="text"
            placeholder="Paste image URL here (e.g., https://example.com/image.jpg)"
            value={imageURL}
            onChange={(e) => setImageURL(e.target.value)}
            className="w-full md:w-2/3 px-4 py-2 border rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <div className="flex gap-2">
            <button
              onClick={handleAnalyze}
              className="px-6 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 transition disabled:bg-blue-300"
              disabled={loading || isRequestPending.current}
            >
              Analyze
            </button>
            <button
              onClick={handleReset}
              className="px-6 py-2 bg-gray-600 text-white rounded-md hover:bg-gray-700 transition"
            >
              Reset
            </button>
          </div>
        </div>

        {loading && (
          <div className="flex justify-center items-center">
            <svg
              className="animate-spin h-8 w-8 text-blue-600"
              xmlns="http://www.w3.org/2000/svg"
              fill="none"
              viewBox="0 0 24 24"
            >
              <circle
                className="opacity-25"
                cx="12"
                cy="12"
                r="10"
                stroke="currentColor"
                strokeWidth="4"
              ></circle>
              <path
                className="opacity-75"
                fill="currentColor"
                d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
              ></path>
            </svg>
            <span className="ml-2 text-gray-600 text-lg">Analyzing...</span>
          </div>
        )}

        {error && <p className="text-red-600 text-lg">{error}</p>}

        {analysis && (
          <div className="mt-10 flex flex-col md:flex-row items-start gap-8">
            {/* Image */}
            {analysis.image_url && (
              <img
                src={analysis.image_url}
                alt="Fashion"
                className="w-full md:w-1/2 rounded-xl shadow-md object-cover"
              />
            )}

            {/* Results */}
            <div className="flex-1 text-left">
              {analysis.colors && (
                <>
                  <h2 className="text-2xl font-semibold mb-4">Dominant Colors</h2>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {analysis.colors.map((color, index) => (
                      <div key={index} className="flex items-center gap-3">
                        <div
                          className="w-10 h-10 rounded shadow-md border"
                          style={{ backgroundColor: color.hex || '#000000' }}
                        ></div>
                        <div>
                          <p className="font-mono">{color.hex || 'N/A'}</p>
                          <p className="text-sm text-gray-600">
                            {(color.percentage ? color.percentage * 100 : 0).toFixed(1)}%
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                </>
              )}

              {analysis.predictions && (
                <>
                  <div className="mt-6">
                    <h3 className="text-xl font-medium">Pattern</h3>
                    <p className="text-lg text-gray-700">
                      {analysis.predictions.pattern?.predicted || 'N/A'}
                    </p>
                  </div>

                  <div className="mt-4">
                    <h3 className="text-xl font-medium">Style</h3>
                    <p className="text-lg text-gray-700">
                      {analysis.predictions.style?.predicted || 'N/A'}
                    </p>
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}