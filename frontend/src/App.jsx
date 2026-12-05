import Landing from './pages/Landing'
import PatientPage from './pages/PatientPage'
import NursePage from './pages/NursePage'

// Three screens, one app: "/" is the landing page, "/patient" the voice desk, "/nurse" the triage console.
export default function App() {
  const p = location.pathname
  if (p.startsWith('/nurse')) return <NursePage />
  if (p.startsWith('/patient')) return <PatientPage />
  return <Landing />
}
