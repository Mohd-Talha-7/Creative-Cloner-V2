import { useState } from 'react'

function CopyButton({ text }) {
    const [copied, setCopied] = useState(false)

    const handleCopy = () => {
        navigator.clipboard.writeText(text)
        setCopied(true)
        setTimeout(() => setCopied(false), 2000)
    }

    return (
        <button className={`copy-btn ${copied ? 'copied' : ''}`} onClick={handleCopy}>
            {copied ? '✓ Copied' : 'Copy'}
        </button>
    )
}

function SceneCard({ scene }) {
    return (
        <div className="scene-card">
            <div className="scene-card-header">
                <div className="scene-number">
                    <div className="scene-badge">{scene.scene_number}</div>
                    <h3>Scene {scene.scene_number}</h3>
                </div>
                {scene.duration_seconds && (
                    <span className="scene-duration">~{scene.duration_seconds}s</span>
                )}
            </div>

            <div className="scene-card-body">
                {scene.original_description && (
                    <p className="scene-original">
                        Original: {scene.original_description}
                    </p>
                )}

                <div className="scene-meta">
                    {scene.environment && (
                        <div className="meta-item">
                            <div className="meta-label">🏠 Environment</div>
                            <div className="meta-value">{scene.environment}</div>
                        </div>
                    )}
                    {scene.lighting && (
                        <div className="meta-item">
                            <div className="meta-label">💡 Lighting</div>
                            <div className="meta-value">{scene.lighting}</div>
                        </div>
                    )}
                    {scene.camera && (
                        <div className="meta-item">
                            <div className="meta-label">🎥 Camera</div>
                            <div className="meta-value">{scene.camera}</div>
                        </div>
                    )}
                </div>

                {scene.image_prompt && (
                    <div className="prompt-block">
                        <div className="prompt-header">
                            <span className="prompt-label image">🖼️ Image Prompt</span>
                            <CopyButton text={scene.image_prompt} />
                        </div>
                        <div className="prompt-text">{scene.image_prompt}</div>
                    </div>
                )}

                {scene.video_prompt && (
                    <div className="prompt-block">
                        <div className="prompt-header">
                            <span className="prompt-label video">🎬 Video Prompt</span>
                            <CopyButton text={scene.video_prompt} />
                        </div>
                        <div className="prompt-text">{scene.video_prompt}</div>
                    </div>
                )}

                {scene.dialogue && scene.dialogue !== 'none' && (
                    <div className="prompt-block">
                        <div className="prompt-header">
                            <span className="prompt-label" style={{ color: '#0984e3' }}>💬 Suggested Dialogue</span>
                            <CopyButton text={scene.dialogue} />
                        </div>
                        <div className="prompt-text" style={{ borderLeft: '4px solid #0984e3', background: '#f0f8ff' }}>
                            "{scene.dialogue}"
                        </div>
                    </div>
                )}
            </div>
        </div>
    )
}

function ResultsSection({ data, onReset }) {
    const { analysis, product_description, prompts, video_duration, frames_extracted } = data
    const scenes = prompts?.scenes || []
    const musicAndSound = prompts?.music_and_sound || analysis?.music_and_sound || ''

    return (
        <div className="results-section">
            <div className="results-header">
                <h2>🎯 Recreation Prompts</h2>
                <button className="reset-btn" onClick={onReset}>← Start Over</button>
            </div>

            {/* Product Description */}
            {(prompts?.product_description || product_description) && (
                <div className="product-card">
                    <div className="card-label">Your Product</div>
                    <p>{prompts?.product_description || product_description}</p>
                </div>
            )}

            {/* Presenter Description */}
            {(prompts?.presenter_description || analysis?.presenter_summary) && (
                <div className="product-card">
                    <div className="card-label" style={{ color: '#e17055' }}>👤 Presenter from Original Video</div>
                    <p>{prompts?.presenter_description || analysis?.presenter_summary}</p>
                </div>
            )}

            {/* Video Summary */}
            {analysis && (
                <div className="summary-card">
                    <div className="card-label">Original Video Analysis</div>
                    <p>{analysis.video_summary}</p>
                    <div className="summary-stats">
                        <div className="stat">
                            <span className="stat-value">{analysis.total_scenes || scenes.length}</span>
                            <span className="stat-label">Scenes</span>
                        </div>
                        <div className="stat">
                            <span className="stat-value">{video_duration}s</span>
                            <span className="stat-label">Duration</span>
                        </div>
                        <div className="stat">
                            <span className="stat-value">{frames_extracted}</span>
                            <span className="stat-label">Frames Analyzed</span>
                        </div>
                    </div>
                </div>
            )}

            {/* Scene Cards */}
            {scenes.map((scene) => (
                <SceneCard key={scene.scene_number} scene={scene} />
            ))}

            {/* Music Direction */}
            {musicAndSound && (
                <div className="music-card">
                    <div className="card-label">🎵 Music & Sound Direction</div>
                    <p>{musicAndSound}</p>
                </div>
            )}
        </div>
    )
}

export default ResultsSection
