import { useState } from 'react';

interface GameImageProps {
  /** BGG thumbnail (about 200x150): light, drawn at once */
  thumbnail?: string | null;
  /** original image: sharp, loaded only near the screen */
  image?: string | null;
  alt: string;
  className?: string;
}

/**
 * The picture of a game in the library grid (GH-12). The thumbnail shows at
 * once; the full image loads lazily and fades in over it, so scrolling stays
 * smooth and the card ends up sharp on a phone. Without a thumbnail (games
 * imported before GH-12) the full image is shown as before, but lazily.
 */
export const GameImage = ({ thumbnail, image, alt, className = '' }: GameImageProps) => {
  const [loaded, setLoaded] = useState<string | null>(null);
  const full = image || thumbnail;
  const showFull = !thumbnail || thumbnail === full || loaded === full;

  return (
    <div className={`relative h-full w-full ${className}`}>
      {thumbnail && thumbnail !== full && (
        <img
          src={thumbnail}
          alt=""
          aria-hidden="true"
          decoding="async"
          className="absolute inset-0 h-full w-full object-cover"
          data-testid="game-image-thumbnail"
        />
      )}
      {full && (
        <img
          src={full}
          alt={alt}
          loading="lazy"
          decoding="async"
          onLoad={() => setLoaded(full)}
          className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-300 ${showFull ? 'opacity-100' : 'opacity-0'}`}
          data-testid="game-image-full"
        />
      )}
    </div>
  );
};
