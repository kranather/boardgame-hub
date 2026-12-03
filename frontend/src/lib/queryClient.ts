// The cache of server data (F5-02, TanStack Query). One client for the app:
// the pages read through useQuery, and the AuthContext empties it when the
// session ends so the next user never sees the cache of the previous one.
import { QueryClient } from '@tanstack/react-query';
import type { HttpError } from './types';

// A refused request (4xx) will not change by asking again: only network
// errors and 5xx are retried, once.
export const shouldRetry = (failureCount: number, error: unknown) => {
  const status = (error as HttpError | null)?.response?.status;
  if (status && status >= 400 && status < 500) return false;
  return failureCount < 1;
};

export const createQueryClient = () =>
  new QueryClient({
    defaultOptions: {
      queries: {
        retry: shouldRetry,
        // data is shown from the cache while it is refreshed in the background
        staleTime: 10 * 1000,
        // polling stops while the tab is hidden and the data is reloaded when
        // the user comes back (the default of refetchIntervalInBackground)
        refetchOnWindowFocus: true,
      },
    },
  });

export const queryClient = createQueryClient();

// Keys of the queries, in one place: a mutation invalidates by key.
export const queryKeys = {
  notifications: ['notifications'],
  notificationsDropdown: ['notifications', 'dropdown'],
  notificationsHistory: ['notifications', 'history'],
  groups: ['groups'],
  group: (id: string) => ['groups', id],
  session: (id: string) => ['sessions', id],
  game: (id: string) => ['games', id],
  availableGames: (groupId: string, source?: string) => ['available-games', groupId, source],
  library: (params?: unknown) => ['library', params],
  importStatus: ['import-status'],
};
