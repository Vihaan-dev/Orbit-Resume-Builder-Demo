import { useEffect } from 'react'
import { Orbit } from 'lucide-react'
import './brand-header.css'
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import EditorApp from '../App'
import { isFromReach } from '../auth/reachMessaging'
import Home from './pages/Home'

function App() {
    const navigate = useNavigate()

    useEffect(() => {
        const handleMessage = (event: MessageEvent) => {
            if (!isFromReach(event)) return
            if (event.data && event.data.type === 'NAVIGATE_HOME') {
                navigate('/home')
            }
        }
        window.addEventListener('message', handleMessage)
        return () => window.removeEventListener('message', handleMessage)
    }, [navigate])

    return (
        <>
        {import.meta.env.VITE_ORBIT_DEMO === 'true' && (
            <header className="orbit-brand-header">
                <div className="orbit-brand-decoration" aria-hidden="true" />
                <div className="orbit-brand-lockup">
                    <div className="orbit-brand-mark" aria-hidden="true"><Orbit size={28} strokeWidth={1.7} /></div>
                    <div className="orbit-brand-name">Orbit <span>Resume Builder</span></div>
                </div>
                <div className="orbit-brand-note">Demo forked from the version deployed at IIT Bombay.</div>
            </header>
        )}
        <Routes>
            <Route path="/" element={<Navigate to="/home" replace />} />
            <Route path="/home" element={<Home />} />
            <Route path="/editor/:resumeId" element={<EditorApp />} />
            <Route path="/editor" element={<EditorApp />} />
        </Routes>
        </>
    )
}

export default App
