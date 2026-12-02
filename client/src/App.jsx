import { useEffect, useState } from "react";

export default function App() {
  const [health, setHealth] = useState("checking...");
  // const apiUrl = import.meta.env.VITE_API_URL || "http://localhost:5000";
  const apiUrl = import.meta.env.VITE_API_URL ?? "";

  useEffect(() => {
    fetch(`${apiUrl}/health`)
      .then((r) => r.json())
      .then((data) => setHealth(`${data.status} (${data.env})`))
      .catch(() => setHealth("unreachable"));
  }, [apiUrl]);

  return (
    <main
      style={{
        fontFamily: "system-ui, sans-serif",
        padding: "2rem",
        maxWidth: 480,
        margin: "0 auto",
      }}
    >
      <h1>Tufike</h1>
      <p>Hello world — Phase 3 environment check.</p>
      <p>
        <strong>API Health:</strong> {health}
      </p>
    </main>
  );
}
