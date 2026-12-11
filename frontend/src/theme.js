// Gespeicherte Wahl, sonst die Einstellung des Betriebssystems
export function prefersDark() {
  const saved = localStorage.getItem('chrony_theme')
  return saved ? saved === 'dark' : !!window.matchMedia?.('(prefers-color-scheme: dark)').matches
}
