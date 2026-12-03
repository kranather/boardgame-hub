// The "Add Game Manually" dialog. Not shown on purpose: the only source of
// games is the BGG import (open decision Q7 in docs/plans/IMPROVEMENT_PLAN.md).
// Put <ManualAddDialog api={api} onAdded={fetchLibrary} disabled={...} /> in
// LibraryHeader to bring it back.
import { t } from 'i18next';
import { useState, type FormEvent } from 'react';
import type { AxiosInstance } from 'axios';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '../ui/dialog';
import { Plus } from 'lucide-react';
import { toast } from 'sonner';
import { errorMessage } from '../../lib/api';

const EMPTY_GAME = {
  canonical_name: '', min_players: '', max_players: '', playing_time: '', weight: '',
  year_released: '', genres: '', categories: '', image_url: '', description: '',
};

export const ManualAddDialog = ({ api, onAdded, disabled = false }: { api: () => AxiosInstance; onAdded: () => void; disabled?: boolean }) => {
  const [addDialogOpen, setAddDialogOpen] = useState(false);
  const [newGame, setNewGame] = useState(EMPTY_GAME);
  const [adding, setAdding] = useState(false);

  const handleAddManual = async (e: FormEvent) => {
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
      toast.success(t('library.manual.added'));
      setNewGame(EMPTY_GAME);
      setAddDialogOpen(false);
      onAdded();
    } catch (error) {
      toast.error(errorMessage(error, t('library.manual.addFailed')));
    } finally {
      setAdding(false);
    }
  };

  return (
    <Dialog open={addDialogOpen} onOpenChange={setAddDialogOpen}>
      <DialogTrigger asChild>
        <Button className="rounded-full bg-primary hover:bg-primary/90 btn-hover gap-2" disabled={disabled} data-testid="add-game-btn">
          <Plus className="h-4 w-4" /> {t('library.manual.add')}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-w-lg max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{t('library.manual.title')}</DialogTitle>
          <DialogDescription>
            {t('library.manual.description')}
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleAddManual} className="space-y-4 mt-4">
          <div className="space-y-2">
            <Label htmlFor="gameName">{t('library.manual.name')}</Label>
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
              <Label htmlFor="minPlayers">{t('library.manual.minPlayers')}</Label>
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
              <Label htmlFor="maxPlayers">{t('library.manual.maxPlayers')}</Label>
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
              <Label htmlFor="yearReleased">{t('library.manual.year')}</Label>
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
              <Label htmlFor="playingTime">{t('library.manual.time')}</Label>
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
              <Label htmlFor="weight">{t('library.manual.weight')}</Label>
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
            <Label htmlFor="imageUrl">{t('settings.profile.avatarUrl')}</Label>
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
                  alt={t('settings.appearance.preview')}
                  className="h-20 w-20 object-cover rounded-lg border border-border"
                  onError={(e) => { e.currentTarget.style.display = 'none'; }}
                />
              </div>
            )}
          </div>
          <div className="space-y-2">
            <Label htmlFor="categories">{t('library.manual.categories')}</Label>
            <Input
              id="categories"
              placeholder={t('library.manual.categoriesPlaceholder')}
              value={newGame.categories}
              onChange={(e) => setNewGame({ ...newGame, categories: e.target.value })}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="genres">{t('library.manual.mechanics')}</Label>
            <Input
              id="genres"
              placeholder={t('library.manual.mechanicsPlaceholder')}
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
            {adding ? t('library.manual.adding') : t('library.manual.add')}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
};
