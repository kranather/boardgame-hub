// Shapes of what the backend sends, as far as the helpers of src/lib read
// them (F6-03). Only the fields the code uses: the pages are still JavaScript
// and will bring the rest with them as they are converted.

export interface Owner {
  user_id: string;
  nickname: string;
  preferred_color?: string | null;
  is_me?: boolean;
}

export interface AvailableGame extends BoardGame {
  edition_group?: string | null;
  owners?: Owner[];
  incompatible?: boolean;
  is_best?: boolean;
  is_visible?: boolean;
}

export interface AvailableGamesResponse {
  group_size: number;
  games?: AvailableGame[] | null;
}

export interface LibraryGame extends BoardGame {
  is_visible?: boolean;
}

export interface Person {
  nickname?: string | null;
  display_name?: string | null;
  avatar_url?: string | null;
  color?: string | null;
  preferred_color?: string | null;
}

export type SessionStatus = 'proposed' | 'voting' | 'tie_break' | 'closed' | 'cancelled';

export interface SessionSummary {
  status: string;
}

export interface BoardGame {
  id: string;
  canonical_name: string;
  min_players?: number | null;
  max_players?: number | null;
  player_count?: Record<string, string> | null;
  genres?: string[];
  categories?: string[];
  weight?: number | null;
  average_rating?: number | null;
  playing_time?: number | null;
  year_released?: number | null;
  image_url?: string | null;
  /** BGG thumbnail, about 200x150 (GH-12); missing for games imported before */
  thumbnail_url?: string | null;
  description?: string | null;
  bgg_id?: string | null;
  subtype?: string | null;
  parent_bgg_id?: string | null;
  metadata_sources?: Array<{ source: string; data: Record<string, unknown>; last_updated: string }>;
}

export interface GroupMember extends Person {
  user_id: string;
  role: 'admin' | 'member';
  joined_at?: string;
}

export interface GroupInvitation {
  id: string;
  code: string;
  used?: boolean;
}

export interface PlayGroup {
  id: string;
  name: string;
  members: GroupMember[];
  invitations?: GroupInvitation[];
  created_at?: string;
  created_by?: string;
}

// The import job of GET /bgg/import-collection/status
export interface ImportJob {
  status: 'idle' | 'running' | 'done' | string;
  total: number;
  processed: number;
  imported: number;
  skipped: number;
  errors: number;
  games?: string[];
}

export interface BggSearchResult {
  bgg_id: string;
  name: string;
  year?: number | null;
}

export interface LibraryFiltersState {
  players: number | null;
  bestOnly: boolean;
  minWeight: number | null;
  maxWeight: number | null;
  minTime: number | null;
  maxTime: number | null;
}

export interface PollVote {
  user_id: string;
  option_id: string;
  expansion_ids?: string[];
  voted_at?: string;
}

export interface DateOption {
  id: string;
  date: string;
  time?: string | null;
}

export interface GameOption {
  id: string;
  boardgame_id: string;
  expansion_ids?: string[];
}

export interface DatePoll {
  id?: string;
  poll_type: 'date';
  options: DateOption[];
  votes: PollVote[];
}

export interface GamePoll {
  id?: string;
  poll_type: 'boardgame';
  options: GameOption[];
  votes: PollVote[];
}

export interface SessionParticipant extends Person {
  user_id: string;
  status: 'pending' | 'accepted' | 'declined' | string;
  responded_at?: string | null;
}

export interface GameSession {
  id: string;
  play_group_id: string;
  created_by: string;
  status: SessionStatus | string;
  deadline?: string | null;
  participants: SessionParticipant[];
  date_selection_type: 'fixed' | 'poll' | string;
  fixed_date?: string | null;
  date_poll?: DatePoll | null;
  game_selection_type: 'fixed' | 'poll' | string;
  fixed_boardgame_id?: string | null;
  fixed_expansion_ids?: string[] | null;
  game_poll?: GamePoll | null;
  final_date?: string | null;
  final_boardgame_id?: string | null;
  summary?: string | null;
  created_at: string;
}

export interface NotificationData {
  session_id?: string;
  group_id?: string;
  invite_response?: string | null;
}

export interface AppNotification {
  id?: string;
  title?: string;
  message?: string;
  read?: boolean;
  notification_type?: string;
  data?: NotificationData | null;
}

// What of an axios error the code reads
export interface HttpError {
  response?: { status?: number; data?: { detail?: unknown } };
  request?: unknown;
}

// The profile of the signed-in user (GET /auth/me): the fields the app reads.
// The rest of the body is kept as it comes.
export interface User {
  id: string;
  email?: string;
  nickname?: string;
  display_name?: string | null;
  avatar_url?: string | null;
  preferred_color?: string | null;
  preferred_group_id?: string | null;
  theme_preference?: string | null;
  bgg_username?: string | null;
  calendar_token?: string | null;
  google_calendar_id?: string | null;
  google_calendar_name?: string | null;
  google_calendar_integration_enabled?: boolean;
  notification_settings?: Record<string, unknown>;
  oauth_accounts?: Array<{ provider: string; granted_scopes?: string[] }>;
  [key: string]: unknown;
}
