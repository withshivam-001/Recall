import type { Config } from "tailwindcss";
export default { content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"], theme: { extend: { colors: { recall: { blue: "#1A73E8", ink: "#202124", muted: "#5F6368", line: "#DADCE0", wash: "#F8F9FA" } } } }, plugins: [] } satisfies Config;
