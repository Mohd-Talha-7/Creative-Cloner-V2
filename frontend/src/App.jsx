import { useState } from 'react'
import './App.css'
import UploadSection from './components/UploadSection'
import LoadingSection from './components/LoadingSection'
import ResultsSection from './components/ResultsSection'

function App() {
  const [state, setState] = useState('upload') // upload | loading | results
  const [results, setResults] = useState(null)
  const [error, setError] = useState(null)

  const handleAnalyze = async (videoFile, imageFile) => {
    setState('loading')
    setError(null)

    const formData = new FormData()
    formData.append('video', videoFile)
    formData.append('image', imageFile)

    try {
      const response = await fetch('http://localhost:8000/analyze', {
        method: 'POST',
        body: formData,
      })

      if (!response.ok) {
        const err = await response.json()
        throw new Error(err.detail || 'Analysis failed')
      }

      const data = await response.json()
      setResults(data)
      setState('results')
    } catch (err) {
      setError(err.message)
      setState('upload')
    }
  }

  const handleReset = () => {
    setState('upload')
    setResults(null)
    setError(null)
  }

  return (
    <div className="app">
      <header className="app-header">
        <div className="header-content">
          <div className="logo">
            <span className="logo-icon">🎬</span>
            <h1>Creative Cloner</h1>
          </div>
          <p className="tagline">Recreate viral videos with your product</p>
        </div>
      </header>

      <main className="app-main">
        {error && (
          <div className="error-banner">
            <span>⚠️</span>
            <p>{error}</p>
            <button onClick={() => setError(null)}>✕</button>
          </div>
        )}

        {state === 'upload' && <UploadSection onAnalyze={handleAnalyze} />}
        {state === 'loading' && <LoadingSection />}
        {state === 'results' && <ResultsSection data={results} onReset={handleReset} />}
      </main>
    </div>
  )
}

export default App
