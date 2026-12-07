"use client";

import Link from "next/link";
import { useState } from "react";
import { Alert } from "@/components/Badge";
import { api, problemText, unwrap } from "@/lib/api";
import { usePolled } from "@/lib/usePolled";

const fetchProjects = () => unwrap(api.GET("/api/projects"));

export default function Home() {
  const { data, error: loadError, reload } = usePolled(fetchProjects);
  const projects = data ?? [];
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    const { error: err } = await api.POST("/api/projects", { body: { name, local_only: false } });
    if (err) return setError(problemText(err));
    setName("");
    reload();
  }

  return (
    <>
      <h1>Dự án</h1>
      <Alert message={error ?? loadError} />
      <form className="card row" onSubmit={create}>
        <div>
          <label htmlFor="ten-du-an">Tên dự án mới</label>
          <input id="ten-du-an" type="text" required value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <button type="submit">Tạo dự án</button>
      </form>
      {projects.length === 0 ? (
        <p className="muted">Chưa có dự án nào.</p>
      ) : (
        <ul>
          {projects.map((p) => (
            <li key={p.id}><Link href={`/projects/${p.id}`}>{p.name}</Link></li>
          ))}
        </ul>
      )}
    </>
  );
}
