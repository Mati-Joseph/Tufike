export default function ThemeToggle({ theme, onToggle }) {
  const nextTheme = theme === "light" ? "dark" : "light";

  return (
    <button
      type="button"
      className="theme-toggle"
      onClick={onToggle}
      aria-label={`Switch to ${nextTheme} theme`}
      title={`Switch to ${nextTheme} theme`}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
        {theme === "light" ? (
          <>
            <circle cx="12" cy="12" r="3.6" />
            <path d="M12 2.75v2M12 19.25v2M21.25 12h-2M4.75 12h-2m15.5-6.5-1.4 1.4M7.15 16.85l-1.4 1.4m12.5 0-1.4-1.4m-9.7-9.7-1.4-1.4" />
          </>
        ) : (
          <path d="M20.2 15.2A8.3 8.3 0 0 1 8.8 3.8 8.4 8.4 0 1 0 20.2 15.2Z" />
        )}
      </svg>
      <span>{theme === "light" ? "Dark" : "Light"}</span>
    </button>
  );
}
