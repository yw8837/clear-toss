import { useEffect, useState } from "react";
import { REPORT_PHOTO_LIMIT, REPORT_PHOTO_MAX_BYTES } from "../lib/api";

const ACCEPTED = "image/jpeg,image/png,image/webp";

interface Props {
  photos: File[];
  onChange: (photos: File[]) => void;
  onError: (message: string) => void;
}

export default function PhotoPicker({ photos, onChange, onError }: Props) {
  const [previews, setPreviews] = useState<string[]>([]);

  useEffect(() => {
    const urls = photos.map((photo) => URL.createObjectURL(photo));
    setPreviews(urls);
    return () => urls.forEach((url) => URL.revokeObjectURL(url));
  }, [photos]);

  function pickPhotos(event: React.ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (!picked.length) return;
    if (picked.some((file) => file.size > REPORT_PHOTO_MAX_BYTES)) {
      onError("사진 한 장은 5MB 이하여야 해요.");
      return;
    }
    onError("");
    onChange([...photos, ...picked].slice(0, REPORT_PHOTO_LIMIT));
  }

  return (
    <div className="photo-field">
      <div className="photo-head">
        <span>사진 (선택, 최대 {REPORT_PHOTO_LIMIT}장)</span>
        <label className="photo-add">
          사진 고르기
          <input
            type="file"
            accept={ACCEPTED}
            multiple
            onChange={pickPhotos}
            disabled={photos.length >= REPORT_PHOTO_LIMIT}
          />
        </label>
      </div>
      {previews.length > 0 && (
        <ul className="photo-list">
          {previews.map((url, index) => (
            <li key={url}>
              <img src={url} alt={`첨부한 사진 ${index + 1}`} />
              <button
                type="button"
                onClick={() => onChange(photos.filter((_, i) => i !== index))}
                aria-label={`사진 ${index + 1} 빼기`}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
      <p className="hint">
        얼굴이나 차 번호는 안 나오게 찍어 주세요. 시설이 잘 보이면 좋아요.
      </p>
    </div>
  );
}
