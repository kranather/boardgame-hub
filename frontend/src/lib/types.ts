// Shapes of what the backend sends, as far as the helpers of src/lib read
// them (F6-03). Only the fields the code uses: the pages are still JavaScript
// and will bring the rest with them as they are converted.

export interface Owner {
  user_id: string;
  nickname: string;
  is_me?: boolean;
}

export interface AvailableGame {
  id: string;
  edition_group?: string | null;
  owners?: Owner[];
  incompatible?: boolean;
  is_visible?: boolean;
}

export interface AvailableGamesResponse {
  group_size: number;
  games?: AvailableGame[] | null;
}

export interface LibraryGame {
  id: string;
  is_visible?: boolean;
}

export interface Person {
  nickname?: string | null;
  color?: string | null;
  preferred_color?: string | null;
}

export type SessionStatus = 'proposed' | 'voting' | 'tie_break' | 'closed' | 'cancelled';

export interface SessionSummary {
  status: string;
}

export interface NotificationData {
  session_id?: string;
  group_id?: string;
  invite_response?: string | null;
}

export interface AppNotification {
  id?: string;
  read?: boolean;
  notification_type?: string;
  data?: NotificationData | null;
}

// What of an axios error the code reads
export interface HttpError {
  response?: { status?: number; data?: { detail?: unknown } };
  request?: unknown;
}
