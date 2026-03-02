import { useState, useRef } from 'react'

function UploadSection({ onAnalyze }) {
    const [video, setVideo] = useState(null)
    const [image, setImage] = useState(null)
    const [videoDrag, setVideoDrag] = useState(false)
    const [imageDrag, setImageDrag] = useState(false)
    const videoRef = useRef()
    const imageRef = useRef()

    const handleDrop = (e, type) => {
        e.preventDefault()
        type === 'video' ? setVideoDrag(false) : setImageDrag(false)
        const file = e.dataTransfer.files[0]
        if (file) {
            type === 'video' ? setVideo(file) : setImage(file)
        }
    }

    const handleDragOver = (e, type) => {
        e.preventDefault()
        type === 'video' ? setVideoDrag(true) : setImageDrag(true)
    }

    const handleDragLeave = (type) => {
        type === 'video' ? setVideoDrag(false) : setImageDrag(false)
    }

    const canAnalyze = video && image

    return (
        <div className="upload-section">
            <h2>Upload Your Files</h2>
            <p className="subtitle">Drop a reference video and your new product/character image to get started</p>

            <div className="upload-grid">
                {/* Video Drop Zone */}
                <div
                    className={`drop-zone ${videoDrag ? 'active' : ''} ${video ? 'has-file' : ''}`}
                    onClick={() => videoRef.current.click()}
                    onDrop={(e) => handleDrop(e, 'video')}
                    onDragOver={(e) => handleDragOver(e, 'video')}
                    onDragLeave={() => handleDragLeave('video')}
                >
                    <input
                        ref={videoRef}
                        type="file"
                        accept="video/*"
                        onChange={(e) => setVideo(e.target.files[0])}
                    />
                    <span className="drop-zone-icon">{video ? '✅' : '🎬'}</span>
                    <div className="drop-zone-label">{video ? 'Video Ready' : 'Reference Video'}</div>
                    <div className="drop-zone-hint">
                        {video ? '' : 'Click or drag & drop a video file'}
                    </div>
                    {video && (
                        <div className="drop-zone-file">
                            <span>📄</span> {video.name}
                        </div>
                    )}
                </div>

                {/* Image Drop Zone */}
                <div
                    className={`drop-zone ${imageDrag ? 'active' : ''} ${image ? 'has-file' : ''}`}
                    onClick={() => imageRef.current.click()}
                    onDrop={(e) => handleDrop(e, 'image')}
                    onDragOver={(e) => handleDragOver(e, 'image')}
                    onDragLeave={() => handleDragLeave('image')}
                >
                    <input
                        ref={imageRef}
                        type="file"
                        accept="image/*"
                        onChange={(e) => setImage(e.target.files[0])}
                    />
                    <span className="drop-zone-icon">{image ? '✅' : '🖼️'}</span>
                    <div className="drop-zone-label">{image ? 'Image Ready' : 'Product / Character Photo'}</div>
                    <div className="drop-zone-hint">
                        {image ? '' : 'Click or drag & drop an image'}
                    </div>
                    {image && (
                        <div className="drop-zone-file">
                            <span>📄</span> {image.name}
                        </div>
                    )}
                </div>
            </div>

            <button
                className="analyze-btn"
                disabled={!canAnalyze}
                onClick={() => onAnalyze(video, image)}
            >
                {canAnalyze ? '🚀 Analyze & Generate Prompts' : 'Upload both files to continue'}
            </button>
        </div>
    )
}

export default UploadSection
