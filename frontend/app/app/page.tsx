"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Search, Plus } from "lucide-react";
import { api, Note } from "@/lib/api";
import { NoteRow } from "@/components/note-row";

export default function Home(){const [notes,setNotes]=useState<Note[]>([]);const [q,setQ]=useState("");const router=useRouter();useEffect(()=>{api<{items:Note[]}>("/notes?limit=8").then(r=>setNotes(r.items)).catch(()=>{});},[]);return <div className="content home-content"><section className="hero"><h1>Find what your team knows.</h1><p>Search decisions, notes, and knowledge across your workspace.</p><form className="searchbox" onSubmit={e=>{e.preventDefault();router.push(`/app/search?q=${encodeURIComponent(q)}`)}}><Search className="searchglyph" size={21}/><input value={q} onChange={e=>setQ(e.target.value)} placeholder="Search notes, decisions, people…"/><kbd className="kbd">⌘ K</kbd></form><div style={{marginTop:16}}><Link href="/app/notes/new" className="button primary" style={{display:"inline-flex",gap:8,alignItems:"center"}}><Plus size={16}/>Create a note</Link></div></section><section className="section"><div className="section-head"><h2>Recently updated</h2><Link href="/app/notes" className="text-button">View all</Link></div>{notes.length?<div className="note-list">{notes.slice(0,5).map(n=><NoteRow key={n.id} note={n}/>)}</div>:<div className="empty">Your workspace is ready for its first note.<br/><Link className="text-button" href="/app/notes/new">Create a note</Link></div>}</section></div>}
