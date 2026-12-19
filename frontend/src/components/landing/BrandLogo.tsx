import React from "react";

export function BrandLogo({
  theme = "dark",
  showTagline = true,
  className = "",
}: {
  theme?: "dark" | "light";
  showTagline?: boolean;
  className?: string;
}) {
  const titleColor = theme === "dark" ? "text-white" : "text-navy-900";
  const tagColor = theme === "dark" ? "text-slate-300" : "text-slate-500";
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <svg
        width="32"
        height="32"
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="shrink-0"
      >
        <rect
          width="32"
          height="32"
          rx="8"
          fill={theme === "dark" ? "#1E293B" : "#0F172A"}
        />
        <path
          d="M16 5.2L7.8 8.6V15.4C7.8 20.9 11.3 25.1 16 26.8C20.7 25.1 24.2 20.9 24.2 15.4V8.6L16 5.2Z"
          stroke="#3B82F6"
          strokeWidth="1.9"
          fill={theme === "dark" ? "#0F172A" : "#1E293B"}
        />
        <path
          d="M12.2 16.1L14.8 18.7L20.1 13.1"
          stroke="#FFFFFF"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span className="flex flex-col leading-none">
        <span className={`font-display text-lg font-extrabold tracking-tight ${titleColor}`}>
          VERIXA
        </span>
        {showTagline && (
          <span className={`hidden sm:block text-[11px] font-medium mt-0.5 ${tagColor}`}>
            Verify Before You Buy.
          </span>
        )}
      </span>
    </span>
  );
}
