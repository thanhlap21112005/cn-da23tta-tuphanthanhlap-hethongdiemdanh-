import { useEffect, useState } from 'react'
import { FaceRecognitionMatch } from '../../services/face'

export type FrameSize = { width: number; height: number }

const stateLabel: Record<FaceRecognitionMatch['attendance_state'], string> = {
  recorded: 'Đã điểm danh',
  already_attended: 'Đã điểm danh',
  stabilizing: 'Đang xác nhận',
  unknown: 'Chưa nhận diện',
  not_requested: 'Chưa xác nhận',
}

function tone(face: FaceRecognitionMatch) {
  if (face.attendance_state === 'recorded' || face.attendance_state === 'already_attended') return 'done'
  if (face.recognized) return 'pending'
  return 'unknown'
}

/**
 * Draws one labelled box per detected face over a video shown with
 * `object-fit: cover`. Boxes arrive in the coordinates of the frame that was
 * uploaded, so they are mapped through the same crop the browser applies.
 */
export function FaceOverlay({ video, faces, frame }: { video: HTMLVideoElement | null; faces: FaceRecognitionMatch[]; frame: FrameSize | null }) {
  const [view, setView] = useState({ width: 0, height: 0 })

  useEffect(() => {
    if (!video) return
    const update = () => setView({ width: video.clientWidth, height: video.clientHeight })
    update()
    const observer = new ResizeObserver(update)
    observer.observe(video)
    return () => observer.disconnect()
  }, [video])

  if (!video || !frame || !faces.length || !view.width || !view.height || !video.videoWidth || !video.videoHeight) return null
  const scale = Math.max(view.width / video.videoWidth, view.height / video.videoHeight)
  const shownWidth = video.videoWidth * scale
  const shownHeight = video.videoHeight * scale
  const offsetX = (view.width - shownWidth) / 2
  const offsetY = (view.height - shownHeight) / 2

  return <div className="face-overlay" aria-hidden="true">
    {faces.map((face, index) => {
      const box = face.bounding_box
      const left = offsetX + (box.x1 / frame.width) * shownWidth
      const top = offsetY + (box.y1 / frame.height) * shownHeight
      const width = ((box.x2 - box.x1) / frame.width) * shownWidth
      const height = ((box.y2 - box.y1) / frame.height) * shownHeight
      const progress = face.attendance_state === 'stabilizing' ? ` ${face.stable_frames}/${face.required_stable_frames}` : ''
      return <div key={`${face.student_id ?? 'face'}-${index}`} className={`face-overlay__box face-overlay__box--${tone(face)}`} style={{ left, top, width, height }}>
        <span>{face.recognized ? `${face.full_name} · ${stateLabel[face.attendance_state]}${progress}` : face.message}</span>
      </div>
    })}
  </div>
}
