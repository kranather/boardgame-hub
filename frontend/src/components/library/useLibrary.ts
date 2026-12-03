// State, loading and actions of the library page (F5-05).
import { t } from 'i18next';
import { useState, useEffect, useRef } from 'react';
import { useQuery, useQueryClient, keepPreviousData } from '@tanstack/react-query';
import { useAuth } from '../../contexts/AuthContext';
import { toast } from 'sonner';
import { isGameVisible, withVisibility } from '../../lib/library';
import { errorMessage } from '../../lib/api';
import { queryKeys } from '../../lib/queryClient';
import type { BggSearchResult, ImportJob, LibraryFiltersState, LibraryGame } from '../../lib/types';

const IMPORT_POLL_INTERVAL_MS = parseInt(import.meta.env.REACT_APP_IMPORT_POLL_INTERVAL_MS, 10) || 5000;

export const useLibrary = ({ navigate }: { navigate: (path: string) => void }) => {
  const { user, api } = useAuth();
  const queryClient = useQueryClient();
  const [searchQuery, setSearchQuery] = useState('');
  const [filters, setFilters] = useState<LibraryFiltersState>({
    minPlayers: null,
    maxPlayers: null,
    minWeight: null,
    maxWeight: null,
    minTime: null,
    maxTime: null,
  });
  const [selectedGameId, setSelectedGameId] = useState<string | null>(null);
  const [importDialogOpen, setImportDialogOpen] = useState(false);
  const [importResultOpen, setImportResultOpen] = useState(false);
  const [bggSearchQuery, setBggSearchQuery] = useState('');
  const [bggResults, setBggResults] = useState<BggSearchResult[]>([]);
  const [bggSearching, setBggSearching] = useState(false);
  const [importing, setImporting] = useState<Record<string, boolean>>({});

  // The list, for the search and filters in use. While they change, the previous
  // list stays on screen: `loading` is only the first load.
  const params = new URLSearchParams();
  if (searchQuery) params.append('search', searchQuery);
  if (filters.minPlayers) params.append('min_players', String(filters.minPlayers));
  if (filters.maxPlayers) params.append('max_players', String(filters.maxPlayers));
  const { data: games = [], isLoading: loading, error: loadError } = useQuery({
    queryKey: queryKeys.library(params.toString()),
    queryFn: async (): Promise<LibraryGame[]> => (await api().get(`/library?${params.toString()}`)).data.games,
    placeholderData: keepPreviousData,
  });
  useEffect(() => {
    if (loadError) toast.error(t('library.loadFailed'));
  }, [loadError]);
  const fetchLibrary = () => queryClient.invalidateQueries({ queryKey: ['library'] });

  // The import job of the user: null | { status, total, processed, ... }.
  // Asked again every time the page opens, and every few seconds while it runs.
  const { data: importStatus = null } = useQuery<ImportJob | null>({
    queryKey: queryKeys.importStatus,
    queryFn: async () => (await api().get('/bgg/import-collection/status')).data,
    staleTime: 0,
    refetchInterval: (query) => (query.state.data?.status === 'running' ? IMPORT_POLL_INTERVAL_MS : false),
  });
  const importJob = importStatus && importStatus.status !== 'idle' ? importStatus : null;
  const setImportJob = (job: ImportJob | null) => queryClient.setQueryData(queryKeys.importStatus, job);

  // a job that was running and is now done: its games are in the library
  const previousJobStatus = useRef<string | null>(null);
  useEffect(() => {
    if (previousJobStatus.current === 'running' && importJob?.status === 'done') {
      queryClient.invalidateQueries({ queryKey: ['library'] });
    }
    previousJobStatus.current = importJob?.status ?? null;
  }, [importJob?.status, queryClient]);

  const handleStartImport = async () => {
    if (!user?.bgg_username) {
      toast.error(t('library.needBggUsername'));
      navigate('/settings');
      return;
    }
    try {
      const res = await api().post('/bgg/import-collection/start');
      setImportJob(res.data);
    } catch (error) {
      toast.error(errorMessage(error, t('library.importStartFailed')));
    }
  };

  const handleAcknowledgeImport = async () => {
    try {
      const res = await api().post('/bgg/import-collection/acknowledge');
      setImportJob(res.data);   // keep data for the result dialog
      setImportResultOpen(true);
      fetchLibrary();
    } catch (error) {
      toast.error(errorMessage(error, t('library.importAckFailed')));
    }
  };

  const handleBggSearch = async () => {
    if (!bggSearchQuery.trim()) return;
    setBggSearching(true);
    try {
      const response = await api().get(`/bgg/search?query=${encodeURIComponent(bggSearchQuery)}`);      
      setBggResults(response.data.results);
    } catch {
      toast.error(t('library.bggSearchFailed'));
    } finally {
      setBggSearching(false);
    }
  };

  const handleBggImport = async (bggId: string) => {
    setImporting({ ...importing, [bggId]: true });
    try {
      await api().post(`/bgg/import/${bggId}`);
      toast.success(t('library.imported'));
      fetchLibrary();
      setImportDialogOpen(false);
    } catch (error) {
      toast.error(errorMessage(error, t('library.importFailed')));
    } finally {
      setImporting({ ...importing, [bggId]: false });
    }
  };

  const handleRemoveFromLibrary = async (gameId: string) => {
    try {
      await api().delete(`/library/${gameId}`);
      toast.success(t('library.removed'));
      fetchLibrary();
    } catch {
      toast.error(t('library.removeFailed'));
    }
  };

  // F5-14: a hidden game stays in the library but is not offered for sessions
  const handleToggleVisibility = async (game: LibraryGame) => {
    const visible = !isGameVisible(game);
    try {
      await api().patch(`/library/${game.id}/visibility`, null, { params: { visible } });
      queryClient.setQueriesData<LibraryGame[]>({ queryKey: ['library'] }, (current) =>
        current ? withVisibility(current, game.id, visible) : current
      );
      toast.success(visible ? t('library.visibleToast') : t('library.hiddenToast'));
    } catch (error) {
      toast.error(errorMessage(error, t('library.visibilityFailed')));
    }
  };

  return {
    api,
    games,
    loading,
    searchQuery,
    setSearchQuery,
    filters,
    setFilters,
    selectedGameId,
    setSelectedGameId,
    importDialogOpen,
    setImportDialogOpen,
    importResultOpen,
    setImportResultOpen,
    bggSearchQuery,
    setBggSearchQuery,
    bggResults,
    bggSearching,
    importing,
    importJob,
    setImportJob,
    handleStartImport,
    handleAcknowledgeImport,
    handleBggSearch,
    handleBggImport,
    handleRemoveFromLibrary,
    handleToggleVisibility,
  };
};

// What the sections of the library page receive
export type Library = ReturnType<typeof useLibrary>;
