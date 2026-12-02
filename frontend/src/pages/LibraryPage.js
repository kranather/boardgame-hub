import { useState, useEffect } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { useNavigate } from 'react-router-dom';
import { Card, CardContent } from '../components/ui/card';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
// Label and Plus are used only by the "Add Game Manually" dialog, disabled
// on purpose (open decision Q7 in docs/plans/IMPROVEMENT_PLAN.md).
// eslint-disable-next-line no-unused-vars
import { Label } from '../components/ui/label';
import { Badge } from '../components/ui/badge';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '../components/ui/dialog';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { Progress } from '../components/ui/progress';
import { toast } from 'sonner';
import { Dice6, Search, Import, Clock, Users, Star, Trash2, Download, Loader2, ExternalLink, CheckCircle2, Eye, EyeOff } from 'lucide-react';
// eslint-disable-next-line no-unused-vars
import { Plus } from 'lucide-react';
import { PlayerCountBar } from '../components/PlayerCountBar';
import { hiddenCount, isGameVisible, withVisibility } from '../lib/library';

const IMPORT_POLL_INTERVAL_MS = parseInt(process.env.REACT_APP_IMPORT_POLL_INTERVAL_MS, 10) || 5000;

export const LibraryPage = () => {
  const { user, api } = useAuth();
  const navigate = useNavigate();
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
  // Manual add dialog state: kept while the dialog is disabled (Q7).
  // eslint-disable-next-line no-unused-vars
  const [addDialogOpen, setAddDialogOpen] = useState(false);
  const [importDialogOpen, setImportDialogOpen] = useState(false);
  const [importResultOpen, setImportResultOpen] = useState(false);
  const [bggSearchQuery, setBggSearchQuery] = useState('');
  const [bggResults, setBggResults] = useState([]);
  const [bggSearching, setBggSearching] = useState(false);
  const [importing, setImporting] = useState({});
  const [importJob, setImportJob] = useState(null); // null | { status, total, processed, ... }

  // Manual add form
  const [newGame, setNewGame] = useState({
    canonical_name: '',
    min_players: '',
    max_players: '',
    playing_time: '',
    weight: '',
    year_released: '',
    genres: '',
    categories: '',
    image_url: '',
    description: '',
  });
  // eslint-disable-next-line no-unused-vars
  const [adding, setAdding] = useState(false);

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
      toast.error(error.response?.data?.detail || 'Failed to start import');
    }
  };

  const handleAcknowledgeImport = async () => {
    try {
      const res = await api().post('/bgg/import-collection/acknowledge');
      setImportJob(res.data);   // keep data for the result dialog
      setImportResultOpen(true);
      fetchLibrary();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to acknowledge import');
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
      toast.error(error.response?.data?.detail || 'Import failed');
    } finally {
      setImporting({ ...importing, [bggId]: false });
    }
  };

  // Submit handler of the disabled manual add dialog (Q7).
  // eslint-disable-next-line no-unused-vars
  const handleAddManual = async (e) => {
    e.preventDefault();
    if (!newGame.canonical_name.trim()) return;
    
    setAdding(true);
    try {
      const payload = {
        canonical_name: newGame.canonical_name,
        min_players: newGame.min_players ? parseInt(newGame.min_players) : null,
        max_players: newGame.max_players ? parseInt(newGame.max_players) : null,
        playing_time: newGame.playing_time ? parseInt(newGame.playing_time) : null,
        weight: newGame.weight ? parseFloat(newGame.weight) : null,
        year_released: newGame.year_released ? parseInt(newGame.year_released) : null,
        genres: newGame.genres ? newGame.genres.split(',').map(g => g.trim()).filter(g => g) : [],
        categories: newGame.categories ? newGame.categories.split(',').map(c => c.trim()).filter(c => c) : [],
        image_url: newGame.image_url || null,
        description: newGame.description || null,
      };
      await api().post('/boardgames', payload);
      toast.success('Game added!');
      setNewGame({
        canonical_name: '',
        min_players: '',
        max_players: '',
        playing_time: '',
        weight: '',
        year_released: '',
        genres: '',
        categories: '',
        image_url: '',
        description: '',
      });
      setAddDialogOpen(false);
      fetchLibrary();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to add game');
    } finally {
      setAdding(false);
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
      toast.error(error.response?.data?.detail || 'Could not change the visibility');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-fade-in" data-testid="library-page">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-foreground">My Library</h1>
          <p className="text-muted-foreground mt-1">
            {games.filter(g => !g.subtype || g.subtype === 'boardgame').length} game{games.filter(g => !g.subtype || g.subtype === 'boardgame').length !== 1 ? 's' : ''} in your collection
          </p>
          <p className="text-xs text-muted-foreground mt-1" data-testid="library-visibility-hint">
            Use the eye on a game to hide it from sessions: it stays in your library but is not offered when you create a session.
            {hiddenCount(games) > 0 && ` ${hiddenCount(games)} hidden.`}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          {/* Import Collection Button — state-driven */}
          {importJob?.status === 'running' ? (
            <Button variant="outline" className="rounded-full gap-2" disabled data-testid="import-collection-btn">
              <Loader2 className="h-4 w-4 animate-spin" /> Import in progress...
            </Button>
          ) : importJob?.status === 'done' ? (
            <Button
              variant="outline"
              className="rounded-full gap-2 border-green-500/50 text-green-400 hover:bg-green-500/10"
              onClick={handleAcknowledgeImport}
              data-testid="import-done-btn"
            >
              <CheckCircle2 className="h-4 w-4" /> Import Done!
            </Button>
          ) : (
            <Button
              variant="outline"
              className="rounded-full gap-2"
              onClick={handleStartImport}
              data-testid="import-collection-btn"
            >
              <Download className="h-4 w-4" /> Import BGG Collection
            </Button>
          )}

          {/* Import result dialog */}
          <Dialog open={importResultOpen} onOpenChange={setImportResultOpen}>
            <DialogContent className="max-w-md">
              <DialogHeader>
                <DialogTitle>Import Complete</DialogTitle>
                <DialogDescription>
                  Here's a summary of your BGG collection import.
                </DialogDescription>
              </DialogHeader>
              {importJob && (
                <div className="space-y-4 mt-4">
                  <div className="grid grid-cols-3 gap-4 text-center">
                    <div className="p-3 rounded-lg bg-green-500/10">
                      <p className="text-2xl font-bold text-green-400">{importJob.imported}</p>
                      <p className="text-xs text-muted-foreground">Imported</p>
                    </div>
                    <div className="p-3 rounded-lg bg-yellow-500/10">
                      <p className="text-2xl font-bold text-yellow-400">{importJob.skipped}</p>
                      <p className="text-xs text-muted-foreground">Already had</p>
                    </div>
                    <div className="p-3 rounded-lg bg-muted">
                      <p className="text-2xl font-bold text-muted-foreground">{importJob.total}</p>
                      <p className="text-xs text-muted-foreground">Total found</p>
                    </div>
                  </div>
                  {importJob.errors > 0 && (
                    <p className="text-sm text-destructive text-center">{importJob.errors} game(s) could not be imported</p>
                  )}
                  {importJob.games?.length > 0 && (
                    <div>
                      <p className="text-sm font-medium text-foreground mb-2">Games imported:</p>
                      <div className="max-h-40 overflow-y-auto space-y-1 scrollbar-thin">
                        {importJob.games.map((name, i) => (
                          <p key={i} className="text-sm text-muted-foreground">• {name}</p>
                        ))}
                      </div>
                    </div>
                  )}
                  <Button
                    onClick={() => { setImportResultOpen(false); setImportJob(null); }}
                    className="w-full rounded-full"
                  >
                    Done
                  </Button>
                </div>
              )}
            </DialogContent>
          </Dialog>

          {/* Search Single Game */}
          <Dialog open={importDialogOpen} onOpenChange={setImportDialogOpen}>
            <DialogTrigger asChild>
              <Button variant="outline" className="rounded-full gap-2" data-testid="import-bgg-btn">
                <Import className="h-4 w-4" /> Search BGG
              </Button>
            </DialogTrigger>
            <DialogContent className="max-w-lg">
              <DialogHeader>
                <DialogTitle>Search BoardGameGeek</DialogTitle>
                <DialogDescription>
                  Search for a specific game on BoardGameGeek to import
                </DialogDescription>
              </DialogHeader>
              <div className="space-y-4 mt-4">
                <div className="flex gap-2">
                  <Input
                    placeholder="Search BoardGameGeek..."
                    value={bggSearchQuery}
                    onChange={(e) => setBggSearchQuery(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && handleBggSearch()}
                    data-testid="bgg-search-input"
                  />
                  <Button onClick={handleBggSearch} disabled={bggSearching} data-testid="bgg-search-btn">
                    {bggSearching ? '...' : 'Search'}
                  </Button>
                </div>
                <div className="max-h-64 overflow-y-auto space-y-2 scrollbar-thin">
                  {bggResults.map((result) => (
                    <div 
                      key={result.bgg_id}
                      className="flex items-center justify-between p-3 rounded-lg bg-secondary/50"
                    >
                      <div>
                        <p className="font-medium text-foreground">{result.name}</p>
                        {result.year && (
                          <p className="text-sm text-muted-foreground">({result.year})</p>
                        )}
                      </div>
                      <Button 
                        size="sm" 
                        onClick={() => handleBggImport(result.bgg_id)}
                        disabled={importing[result.bgg_id]}
                        className="rounded-full"
                        data-testid={`import-btn-${result.bgg_id}`}
                      >
                        {importing[result.bgg_id] ? '...' : 'Import'}
                      </Button>
                    </div>
                  ))}
                  {bggResults.length === 0 && bggSearchQuery && !bggSearching && (
                    <p className="text-center text-muted-foreground py-4">No results found</p>
                  )}
                </div>
              </div>
            </DialogContent>
          </Dialog>

          {/* <Dialog open={addDialogOpen} onOpenChange={setAddDialogOpen}>
            <DialogTrigger asChild>
              <Button className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2" disabled={importJob?.status === 'running'} data-testid="add-game-btn">
                <Plus className="h-4 w-4" /> Add Game
              </Button>
            </DialogTrigger>
            <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
              <DialogHeader>
                <DialogTitle>Add Game Manually</DialogTitle>
                <DialogDescription>
                  Add a game to your collection
                </DialogDescription>
              </DialogHeader>
              <form onSubmit={handleAddManual} className="space-y-4 mt-4">
                <div className="space-y-2">
                  <Label htmlFor="gameName">Game Name *</Label>
                  <Input
                    id="gameName"
                    placeholder="Catan"
                    value={newGame.canonical_name}
                    onChange={(e) => setNewGame({ ...newGame, canonical_name: e.target.value })}
                    required
                    data-testid="game-name-input"
                  />
                </div>
                <div className="grid grid-cols-3 gap-4">
                  <div className="space-y-2">
                    <Label htmlFor="minPlayers">Min Players</Label>
                    <Input
                      id="minPlayers"
                      type="number"
                      min="1"
                      placeholder="2"
                      value={newGame.min_players}
                      onChange={(e) => setNewGame({ ...newGame, min_players: e.target.value })}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="maxPlayers">Max Players</Label>
                    <Input
                      id="maxPlayers"
                      type="number"
                      min="1"
                      placeholder="4"
                      value={newGame.max_players}
                      onChange={(e) => setNewGame({ ...newGame, max_players: e.target.value })}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="yearReleased">Year</Label>
                    <Input
                      id="yearReleased"
                      type="number"
                      min="1900"
                      max="2030"
                      placeholder="2020"
                      value={newGame.year_released}
                      onChange={(e) => setNewGame({ ...newGame, year_released: e.target.value })}
                    />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label htmlFor="playingTime">Playing Time (min)</Label>
                    <Input
                      id="playingTime"
                      type="number"
                      min="1"
                      placeholder="60"
                      value={newGame.playing_time}
                      onChange={(e) => setNewGame({ ...newGame, playing_time: e.target.value })}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="weight">Weight (1-5)</Label>
                    <Input
                      id="weight"
                      type="number"
                      min="1"
                      max="5"
                      step="0.1"
                      placeholder="2.5"
                      value={newGame.weight}
                      onChange={(e) => setNewGame({ ...newGame, weight: e.target.value })}
                    />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="imageUrl">Image URL</Label>
                  <Input
                    id="imageUrl"
                    type="url"
                    placeholder="https://example.com/game-cover.jpg"
                    value={newGame.image_url}
                    onChange={(e) => setNewGame({ ...newGame, image_url: e.target.value })}
                  />
                  {newGame.image_url && (
                    <div className="mt-2">
                      <img 
                        src={newGame.image_url} 
                        alt="Preview" 
                        className="h-20 w-20 object-cover rounded-lg border border-border"
                        onError={(e) => e.target.style.display = 'none'}
                      />
                    </div>
                  )}
                </div>
                <div className="space-y-2">
                  <Label htmlFor="categories">Categories (comma-separated)</Label>
                  <Input
                    id="categories"
                    placeholder="Strategy, Family, Economic"
                    value={newGame.categories}
                    onChange={(e) => setNewGame({ ...newGame, categories: e.target.value })}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="genres">Mechanics (comma-separated)</Label>
                  <Input
                    id="genres"
                    placeholder="Worker Placement, Hand Management"
                    value={newGame.genres}
                    onChange={(e) => setNewGame({ ...newGame, genres: e.target.value })}
                  />
                </div>
                <Button 
                  type="submit" 
                  className="w-full rounded-full"
                  disabled={adding}
                  data-testid="add-game-submit-btn"
                >
                  {adding ? 'Adding...' : 'Add Game'}
                </Button>
              </form>
            </DialogContent>
          </Dialog> */}
        </div>
      </div>

      {/* Import Progress Bar */}
      {importJob && (importJob.status === 'running' || importJob.status === 'done') && (
        <div className="space-y-1.5">
          <Progress
            value={importJob.total > 0 ? Math.round((importJob.processed / importJob.total) * 100) : (importJob.status === 'running' ? 2 : 100)}
            className="h-2"
          />
          <p className="text-xs text-muted-foreground">
            {importJob.status === 'running'
              ? `Processing ${importJob.processed} / ${importJob.total || '?'} games…`
              : `Done — ${importJob.imported} new, ${importJob.skipped} already in library${importJob.errors > 0 ? `, ${importJob.errors} errors` : ''}`
            }
          </p>
        </div>
      )}

      {/* Search & Filters */}
      <div className="flex flex-col sm:flex-row gap-4">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search your library..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="pl-10"
            data-testid="library-search-input"
          />
        </div>
        <Select 
          value={filters.minPlayers?.toString() || 'any'}
          onValueChange={(v) => setFilters({ ...filters, minPlayers: v === 'any' ? null : parseInt(v) })}
        >
          <SelectTrigger className="w-40">
            <SelectValue placeholder="Players" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="any">Any players</SelectItem>
            <SelectItem value="2">2+ players</SelectItem>
            <SelectItem value="3">3+ players</SelectItem>
            <SelectItem value="4">4+ players</SelectItem>
            <SelectItem value="5">5+ players</SelectItem>
            <SelectItem value="6">6+ players</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {/* Games Grid */}
      {(() => {
        const baseGames = games.filter(g => !g.subtype || g.subtype === 'boardgame');
        const expansions = games.filter(g => g.subtype === 'boardgameexpansion');

        if (games.length === 0) {
          return (
            <Card className="bg-card border-border">
              <CardContent className="flex flex-col items-center justify-center py-16">
                <Dice6 className="h-16 w-16 text-muted-foreground mb-4" />
                <h3 className="text-xl font-semibold text-foreground mb-2">No Games Yet</h3>
                <p className="text-muted-foreground text-center max-w-md mb-6">
                  Add games to your library manually or import from BoardGameGeek.
                </p>
                <div className="flex gap-3">
                  <Button variant="outline" className="rounded-full" onClick={() => setImportDialogOpen(true)}>
                    <Import className="h-4 w-4 mr-2" /> Import from BGG
                  </Button>
                </div>
              </CardContent>
            </Card>
          );
        }

        return (
          <div className="space-y-8">
            {/* Boardgames section */}
            {baseGames.length > 0 && (
              <div>
                <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-4">
                  {baseGames.map((game, index) => (
                    <GameCard
                      key={game.id}
                      game={game}
                      index={index}
                      onRemove={() => handleRemoveFromLibrary(game.id)}
                      onToggleVisibility={() => handleToggleVisibility(game)}
                      onSelect={() => setSelectedGameId(game.id)}
                    />
                  ))}
                </div>
              </div>
            )}

            {/* Expansions section */}
            {expansions.length > 0 && (
              <div>
                <div className="flex items-center gap-2 mb-3">
                  <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide">
                    Expansions
                  </h2>
                  <span className="text-xs text-muted-foreground/60">({expansions.length})</span>
                </div>
                <div className="grid grid-cols-3 md:grid-cols-5 lg:grid-cols-7 gap-3">
                  {expansions.map((game, index) => (
                    <GameCard
                      key={game.id}
                      game={game}
                      index={index}
                      small
                      onRemove={() => handleRemoveFromLibrary(game.id)}
                      onToggleVisibility={() => handleToggleVisibility(game)}
                      onSelect={() => setSelectedGameId(game.id)}
                    />
                  ))}
                </div>
              </div>
            )}
          </div>
        );
      })()}

      {selectedGameId && (
        <GameDetailDialog
          gameId={selectedGameId}
          open={!!selectedGameId}
          onClose={() => setSelectedGameId(null)}
          api={api}
        />
      )}
    </div>
  );
};

const GameCard = ({ game, index, onRemove, onToggleVisibility, onSelect, small = false }) => {
  const visible = isGameVisible(game);
  return (
    <Card
      className={`bg-card border-border card-hover group relative overflow-hidden cursor-pointer ${visible ? '' : 'opacity-60'}`}
      style={{ animationDelay: `${index * 30}ms` }}
      onClick={onSelect}
    >
      {game.image_url ? (
        <div className="aspect-square overflow-hidden">
          <img
            src={game.image_url}
            alt={game.canonical_name}
            className="w-full h-full object-cover transition-transform duration-300 group-hover:scale-105"
          />
        </div>
      ) : (
        <div className="aspect-square bg-secondary/50 flex items-center justify-center">
          <Dice6 className={small ? "h-8 w-8 text-muted-foreground" : "h-12 w-12 text-muted-foreground"} />
        </div>
      )}
      <CardContent className={small ? "p-2" : "p-3"}>
        <p className={`font-medium text-foreground truncate ${small ? 'text-xs' : 'text-sm'}`} title={game.canonical_name}>
          {game.canonical_name}
        </p>
        {!small && game.year_released && (
          <p className="text-xs text-muted-foreground">({game.year_released})</p>
        )}
        {!small && (
          <div className="flex flex-wrap items-center gap-2 mt-1 text-xs text-muted-foreground">
            {game.min_players && game.max_players && (
              <span className="flex items-center gap-1">
                <Users className="h-3 w-3" />
                {game.min_players}-{game.max_players}
              </span>
            )}
            {game.playing_time && (
              <span className="flex items-center gap-1">
                <Clock className="h-3 w-3" />
                {game.playing_time}m
              </span>
            )}
            {game.weight && (
              <span className="flex items-center gap-1">
                <Star className="h-3 w-3" />
                {game.weight.toFixed(1)}
              </span>
            )}
          </div>
        )}
        {!small && (
          <div className="flex flex-wrap gap-1 mt-2">
            {game.categories?.slice(0, 2).map((cat, i) => (
              <Badge key={i} variant="outline" className="text-xs py-0">{cat}</Badge>
            ))}
            {game.bgg_id && (
              <Badge variant="secondary" className="text-xs py-0">BGG</Badge>
            )}
          </div>
        )}
      </CardContent>
      <Button
        variant="ghost"
        size="icon"
        className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 transition-opacity bg-background/80 hover:bg-destructive hover:text-destructive-foreground rounded-full h-8 w-8"
        onClick={(e) => { e.stopPropagation(); onRemove(); }}
      >
        <Trash2 className="h-4 w-4" />
      </Button>
      <Button
        variant="ghost"
        size="icon"
        className={`absolute top-2 left-2 transition-opacity bg-background/80 rounded-full h-8 w-8 ${
          visible ? 'opacity-80 hover:opacity-100' : 'text-muted-foreground'
        }`}
        onClick={(e) => { e.stopPropagation(); onToggleVisibility(); }}
        title={visible ? 'Hide from sessions' : 'Hidden from sessions: click to offer it again'}
        aria-label={visible ? 'Hide from sessions' : 'Show in sessions'}
        aria-pressed={!visible}
        data-testid={`library-visibility-${game.id}`}
      >
        {visible ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
      </Button>
    </Card>
  );
};

const weightColor = (w) => {
  if (w <= 2) return { bg: 'bg-green-500/15', text: 'text-green-400', label: 'text-green-400/70' };
  if (w <= 3) return { bg: 'bg-green-500/15', text: 'text-green-400', label: 'text-green-400/70' };
  if (w <= 4) return { bg: 'bg-yellow-500/15', text: 'text-yellow-400', label: 'text-yellow-400/70' };
  return { bg: 'bg-red-500/15', text: 'text-red-400', label: 'text-red-400/70' };
};

const ratingColor = (r) => {
  const floor = Math.min(10, Math.max(1, Math.floor(r)));
  const map = {
    10: '#249563', 9: '#249563',
    8: '#2fc482', 7: '#1d8acd',
    6: '#5369a2', 5: '#5369a2',
    4: '#df4751', 3: '#df4751',
    2: '#db303b', 1: '#db303b',
  };
  return map[floor] ?? '#5369a2';
};

const GameDetailDialog = ({ gameId, open, onClose, api }) => {
  const [game, setGame] = useState(null);
  const [loading, setLoading] = useState(true);
  const [descExpanded, setDescExpanded] = useState(false);

  useEffect(() => {
    if (!gameId) return;
    setLoading(true);
    setDescExpanded(false);
    api().get(`/boardgames/${gameId}`)
      .then((res) => setGame(res.data))
      .catch(() => setGame(null))
      .finally(() => setLoading(false));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gameId]);

  // Intercept Android back gesture / browser back button to close the dialog
  useEffect(() => {
    if (!open) return;
    window.history.pushState({ gameDialog: true }, '');
    const handlePopState = () => onClose();
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  return (
    <Dialog open={open} onOpenChange={(v) => { if (!v) onClose(); }}>
      <DialogContent className="!w-[calc(100%-1.5rem)] sm:!w-full max-w-2xl sm:max-w-3xl max-h-[90vh] overflow-y-auto p-0 rounded-lg">
        {/* Always-present title for screen readers */}
        <DialogTitle className="sr-only">{game?.canonical_name ?? 'Game details'}</DialogTitle>
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
          </div>
        ) : !game ? (
          <div className="flex items-center justify-center py-20">
            <p className="text-muted-foreground">Game not found.</p>
          </div>
        ) : (
          <div className="flex flex-col sm:flex-row">
            {/* Left: image */}
            <div className="sm:w-56 shrink-0">
              {game.image_url ? (
                <img
                  src={game.image_url}
                  alt={game.canonical_name}
                  className="w-full sm:h-full object-contain bg-secondary/30 sm:rounded-l-lg max-h-56 sm:max-h-none"
                />
              ) : (
                <div className="w-full h-56 sm:h-full bg-secondary/50 flex items-center justify-center sm:rounded-l-lg">
                  <Dice6 className="h-16 w-16 text-muted-foreground" />
                </div>
              )}
            </div>

            {/* Right: details */}
            <div className="flex-1 p-6 space-y-4">
              {/* Header: title + weight top-right */}
              <div className="flex items-start justify-between gap-3 pr-6">
                <div className="flex-1 space-y-1">
                  <p className="text-xl font-semibold leading-tight pr-2">
                    {game.canonical_name}
                    {game.year_released && (
                      <span className="ml-2 text-sm font-normal text-muted-foreground">({game.year_released})</span>
                    )}
                  </p>
                  {game.bgg_id && (
                    <a
                      href={`https://boardgamegeek.com/boardgame/${game.bgg_id}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-xs text-primary hover:underline w-fit"
                    >
                      View on BGG <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
                <div className="shrink-0 flex items-start gap-2">
                  {game.average_rating && (() => {
                    const color = ratingColor(game.average_rating);
                    return (
                      <div className="flex flex-col items-center rounded-xl px-3 py-2" style={{ backgroundColor: `${color}22` }}>
                        <div className="flex items-baseline gap-1">
                          <span className="text-2xl font-bold leading-none" style={{ color }}>{game.average_rating.toFixed(1)}</span>
                          <span className="text-sm text-muted-foreground">/ 10</span>
                        </div>
                        <p className="text-[10px] font-semibold uppercase tracking-wide mt-1" style={{ color: `${color}bb` }}>Avg.Rating</p>
                      </div>
                    );
                  })()}
                  {game.weight && (() => {
                    const wc = weightColor(game.weight);
                    return (
                      <div className={`flex flex-col items-center ${wc.bg} rounded-xl px-3 py-2`}>
                        <div className="flex items-baseline gap-1">
                          <span className={`text-2xl font-bold leading-none ${wc.text}`}>{game.weight.toFixed(1)}</span>
                          <span className="text-sm text-muted-foreground">/ 5</span>
                        </div>
                        <p className={`text-[10px] font-semibold uppercase tracking-wide mt-1 ${wc.label}`}>Weight</p>
                      </div>
                    );
                  })()}
                </div>
              </div>

              {/* Description */}
              {game.description && (
                <div>
                  <p className={`text-sm text-muted-foreground leading-relaxed ${descExpanded ? '' : 'line-clamp-3'}`}>
                    {game.description}
                  </p>
                  <button
                    onClick={() => setDescExpanded(!descExpanded)}
                    className="text-xs text-primary mt-1 hover:underline"
                  >
                    {descExpanded ? 'Show less' : 'Read more'}
                  </button>
                </div>
              )}

              {/* Stats: time */}
              {game.playing_time && (
                <div className="flex gap-3">
                  <div className="bg-secondary/40 rounded-lg px-4 py-3 text-center flex-1">
                    <Clock className="h-4 w-4 mx-auto mb-1 text-primary" />
                    <p className="text-sm font-semibold">{game.playing_time} min</p>
                    <p className="text-xs text-muted-foreground">Play time</p>
                  </div>
                </div>
              )}

              {/* Player count — segmented bar */}
              {game.min_players && game.max_players && (
                <div>
                  <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-3">Players</p>
                  <PlayerCountBar game={game} />
                  <div className="flex gap-3 mt-2">
                    <span className="flex items-center gap-1 text-[10px] text-muted-foreground"><span className="w-2 h-2 rounded-sm bg-purple-500 inline-block" />Best</span>
                    <span className="flex items-center gap-1 text-[10px] text-muted-foreground"><span className="w-2 h-2 rounded-sm bg-green-500 inline-block" />Recommended</span>
                    <span className="flex items-center gap-1 text-[10px] text-muted-foreground"><span className="w-2 h-2 rounded-sm bg-red-400 inline-block" />Not recommended</span>
                  </div>
                </div>
              )}

              {/* Categories */}
              {game.categories?.length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">Categories</p>
                  <div className="flex flex-wrap gap-1">
                    {game.categories.map((cat, i) => (
                      <Badge key={i} variant="outline" className="text-xs">{cat}</Badge>
                    ))}
                  </div>
                </div>
              )}

              {/* Mechanics / Genres */}
              {game.genres?.length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">Mechanics</p>
                  <div className="flex flex-wrap gap-1">
                    {game.genres.map((g, i) => (
                      <Badge key={i} variant="secondary" className="text-xs">{g}</Badge>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
        {/* Mobile close button — large tap target, hidden on desktop */}
        <div className="sm:hidden sticky bottom-0 p-3">
          <Button onClick={onClose} variant="outline" className="w-full h-12 text-base rounded-full bg-card">
            Close
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
};

export default LibraryPage;
