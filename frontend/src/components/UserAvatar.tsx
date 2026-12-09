import { useState } from 'react';

interface UserAvatarProps {
  url?: string | null;
  name?: string | null;
  /** background of the initial */
  color: string;
  /** colour of the ring around the photo; no ring when missing */
  ringColor?: string;
  /** size, e.g. "h-8 w-8" */
  className?: string;
  /** size of the initial, e.g. "text-sm" */
  textClassName?: string;
}

/**
 * A member's photo, or the initial of the name when there is no photo or it
 * does not load (GH-8). Google photos are asked without the Referer: Google
 * often refuses them (403/429) when they are loaded from another site.
 */
export const UserAvatar = ({
  url, name, color, ringColor, className = 'h-8 w-8', textClassName = 'text-sm',
}: UserAvatarProps) => {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);

  if (url && url !== failedUrl) {
    return (
      <div
        className={`${className} rounded-full overflow-hidden shrink-0`}
        style={ringColor ? { outline: `2px solid ${ringColor}`, outlineOffset: '2px' } : undefined}
      >
        <img
          src={url}
          alt=""
          referrerPolicy="no-referrer"
          className="h-full w-full object-cover"
          onError={() => setFailedUrl(url)}
          data-testid="user-avatar-photo"
        />
      </div>
    );
  }

  return (
    <div
      className={`${className} rounded-full flex items-center justify-center ${textClassName} font-medium text-white shrink-0`}
      style={{ backgroundColor: color }}
      data-testid="user-avatar-initial"
    >
      {(name || '?')[0].toUpperCase()}
    </div>
  );
};
