import { useState, useEffect } from 'react'

const steps = [
    { label: 'Uploading files to server...', duration: 2000 },
    { label: 'Extracting frames from video...', duration: 4000 },
    { label: 'Analyzing scenes with GPT-4o (SEALCaM)...', duration: 8000 },
    { label: 'Describing your product from the image...', duration: 6000 },
    { label: 'Generating image & video prompts...', duration: 8000 },
]

function LoadingSection() {
    const [currentStep, setCurrentStep] = useState(0)

    useEffect(() => {
        if (currentStep >= steps.length) return
        const timer = setTimeout(() => {
            setCurrentStep((prev) => Math.min(prev + 1, steps.length - 1))
        }, steps[currentStep].duration)
        return () => clearTimeout(timer)
    }, [currentStep])

    return (
        <div className="loading-section">
            <div className="spinner" />
            <h3>Analyzing your video...</h3>
            <p>This usually takes 30–60 seconds</p>

            <div className="loading-steps">
                {steps.map((step, i) => (
                    <div
                        key={i}
                        className={`loading-step ${i < currentStep ? 'done' : ''} ${i === currentStep ? 'active' : ''}`}
                    >
                        <span>{i < currentStep ? '✅' : i === currentStep ? '⏳' : '○'}</span>
                        {step.label}
                    </div>
                ))}
            </div>
        </div>
    )
}

export default LoadingSection
