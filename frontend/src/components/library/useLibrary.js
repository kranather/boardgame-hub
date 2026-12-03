// State, loading and actions of the library page (F5-05).
import { useState, useEffect } from 'react';
import { useAuth } from '../../contexts/AuthContext';
import { toast } from 'sonner';
import { isGameVisible, withVisibility } from '../../lib/library';
import { errorMessage } from '../../lib/api';

const IMPORT_POLL_INTERVAL_MS = parseInt(process.env.REACT_APP_IMPORT_POLL_INTERVAL_MS, 10) || 5000;

export const useLibrary = ({ navigate }) => {
  const { user, api } = useAuth();
  const [games, setGames] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [filters, setFilters] = useState({
    minPlayers: null,
    maxPlayers: null,
    minWeight: null,
    maxWeight: null,
    minTime: null,
    maxTime: null,
  });
  const [selectedGameId, setSelectedGameId] = useState(null);
  const [importDialogOpen, setImportDialogOpen] = useState(false);
  const [importResultOpen, setImportResultOpen] = useState(false);
  const [bggSearchQuery, setBggSearchQuery] = useState('');
  const [bggResults, setBggResults] = useState([]);
  const [bggSearching, setBggSearching] = useState(false);
  const [importing, setImporting] = useState({});
  const [importJob, setImportJob] = useState(null); // null | { status, total, processed, ... }

  const fetchLibrary = async () => {
    try {
      const params = new URLSearchParams();
      if (searchQuery) params.append('search', searchQuery);
      if (filters.minPlayers) params.append('min_players', filters.minPlayers);
      if (filters.maxPlayers) params.append('max_players', filters.maxPlayers);
      
      const response = await api().get(`/library?${params.toString()}`);
      setGames(response.data.games);
    } catch (error) {
      toast.error('Failed to load library');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLibrary();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [api, searchQuery, filters]);

  // Check for an ongoing import when the page first loads
  useEffect(() => {
    fetchImportStatus();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Poll every 2 s while an import is running
  useEffect(() => {
    if (importJob?.status !== 'running') return;
    const interval = setInterval(async () => {
      try {
        const res = await api().get('/bgg/import-collection/status');
        setImportJob(res.data);
        if (res.data.status !== 'running') {
          if (res.data.status === 'done') fetchLibrary();
        }
      } catch {}
    }, IMPORT_POLL_INTERVAL_MS);
    return () => clearInterval(interval);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [importJob?.status]);

  const fetchImportStatus = async () => {
    try {
      const res = await api().get('/bgg/import-collection/status');
      if (res.data.status !== 'idle') setImportJob(res.data);
    } catch {}
  };

  const handleStartImport = async () => {
    if (!user?.bgg_username) {
      toast.error('Please set your BGG username in Settings first');
      navigate('/settings');
      return;
    }
    try {
      const res = await api().post('/bgg/import-collection/start');
      setImportJob(res.data);
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to start import'));
    }
  };

  const handleAcknowledgeImport = async () => {
    try {
      const res = await api().post('/bgg/import-collection/acknowledge');
      setImportJob(res.data);   // keep data for the result dialog
      setImportResultOpen(true);
      fetchLibrary();
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to acknowledge import'));
    }
  };

  const handleBggSearch = async () => {
    if (!bggSearchQuery.trim()) return;
    setBggSearching(true);
    try {
      const response = await api().get(`/bgg/search?query=${encodeURIComponent(bggSearchQuery)}`);      
      setBggResults(response.data.results);
    } catch (error) {
      toast.error('BGG search failed');
    } finally {
      setBggSearching(false);
    }
  };

  const handleBggImport = async (bggId) => {
    setImporting({ ...importing, [bggId]: true });
    try {
      await api().post(`/bgg/import/${bggId}`);
      toast.success('Game imported!');
      fetchLibrary();
      setImportDialogOpen(false);
    } catch (error) {
      toast.error(errorMessage(error, 'Import failed'));
    } finally {
      setImporting({ ...importing, [bggId]: false });
    }
  };

  const handleRemoveFromLibrary = async (gameId) => {
    try {
      await api().delete(`/library/${gameId}`);
      toast.success('Game removed from library');
      fetchLibrary();
    } catch (error) {
      toast.error('Failed to remove game');
    }
  };

  // F5-14: a hidden game stays in the library but is not offered for sessions
  const handleToggleVisibility = async (game) => {
    const visible = !isGameVisible(game);
    try {
      await api().patch(`/library/${game.id}/visibility`, null, { params: { visible } });
      setGames((current) => withVisibility(current, game.id, visible));
      toast.success(visible ? 'Game will be offered for sessions' : 'Game hidden from sessions');
    } catch (error) {
      toast.error(errorMessage(error, 'Could not change the visibility'));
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
