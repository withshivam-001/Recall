"use client";

import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import type { Note } from "@/lib/api";

export function NoteRow({ note }: { note: Note }) {
  return (
    <Link href={`/app/notes/${note.id}`} className="note-row">
      <div>
        <h3 className="note-title">{note.title || "Untitled note"}</h3>
        <p className="note-preview">{note.plain_text_content || "No preview available"}</p>
      </div>
      <div className="note-meta">
        <span className={`status ${note.status}`}>{note.status[0].toUpperCase() + note.status.slice(1)}</span>
        <span>{new Date(note.updated_at).toLocaleDateString("en-US", { month: "short", day: "numeric" })}</span>
        <ArrowUpRight size={15} />
      </div>
    </Link>
  );
}
