// Step 4: a fixed game or a poll of games. Renders the state of useCreateSessionForm (F5-03).
import { t } from 'i18next';
import React from 'react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { RadioGroup, RadioGroupItem } from '../ui/radio-group';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/select';
import { Checkbox } from '../ui/checkbox';
import { ArrowLeft, ArrowRight, Dice6, Users, Plus, Minus, X, Check, Search } from 'lucide-react';
import GameRichItem from '../GameRichItem';
import { cn } from '../../lib/utils';
import { groupEditions, representativeEdition, ownersLabel } from '../../lib/availableGames';
import type { AvailableGame } from '../../lib/types';
import { listImage } from '../../lib/library';
import type { CreateSessionForm } from './useCreateSessionForm';

export const StepGames = ({ availableGames, canProceedStep4, fixedGameId, gameSearch, gameSelectionType, gameSource, groupSize, handleFixedGameSelect, handleGameToggle, openExpansions, playerFilters, selectedExpansionsByGame, selectedGameIds, setFixedGameId, setGameSearch, setGameSelectionType, setGameSource, setOpenExpansions, setPlayerFilters, setSelectedExpansionsByGame, setSelectedGameIds, setShowGameSourcePicker, setSortBy, setStep, showGameSourcePicker, sortBy, navigate }: Pick<CreateSessionForm, 'availableGames' | 'canProceedStep4' | 'fixedGameId' | 'gameSearch' | 'gameSelectionType' | 'gameSource' | 'groupSize' | 'handleFixedGameSelect' | 'handleGameToggle' | 'openExpansions' | 'playerFilters' | 'selectedExpansionsByGame' | 'selectedGameIds' | 'setFixedGameId' | 'setGameSearch' | 'setGameSelectionType' | 'setGameSource' | 'setOpenExpansions' | 'setPlayerFilters' | 'setSelectedExpansionsByGame' | 'setSelectedGameIds' | 'setShowGameSourcePicker' | 'setSortBy' | 'setStep' | 'showGameSourcePicker' | 'sortBy'> & { navigate: (path: string) => void }) => (
  <Card className="bg-card border-border">
    <CardHeader>
      <CardTitle className="text-xl flex items-center gap-2">
        <Dice6 className="h-5 w-5" /> {t('wizard.games.title')}
      </CardTitle>
      <CardDescription>
        {t('wizard.games.description')}
      </CardDescription>
    </CardHeader>
    <CardContent className="space-y-6">
      <RadioGroup value={gameSelectionType} onValueChange={setGameSelectionType}>
        <div className="grid grid-cols-2 gap-4">
          <div 
            className={cn(
              "p-4 rounded-lg border cursor-pointer transition-colors",
              gameSelectionType === 'fixed' ? "border-primary bg-primary/10" : "border-border"
            )}
            onClick={() => setGameSelectionType('fixed')}
          >
            <RadioGroupItem value="fixed" id="game-fixed" className="sr-only" />
            <Label htmlFor="game-fixed" className="cursor-pointer">
              <p className="font-medium text-foreground">{t('wizard.games.single')}</p>
              <p className="text-sm text-muted-foreground">{t('wizard.games.singleHint')}</p>
            </Label>
          </div>
          <div 
            className={cn(
              "p-4 rounded-lg border cursor-pointer transition-colors",
              gameSelectionType === 'poll' ? "border-primary bg-primary/10" : "border-border"
            )}
            onClick={() => setGameSelectionType('poll')}
          >
            <RadioGroupItem value="poll" id="game-poll" className="sr-only" />
            <Label htmlFor="game-poll" className="cursor-pointer">
              <p className="font-medium text-foreground">{t('wizard.games.poll')}</p>
              <p className="text-sm text-muted-foreground">{t('wizard.date.pollHint')}</p>
            </Label>
          </div>
        </div>
      </RadioGroup>

      {availableGames.length === 0 ? (
        <div className="text-center py-8">
          <Dice6 className="h-12 w-12 mx-auto text-muted-foreground mb-3" />
          <p className="text-muted-foreground mb-4">{t('wizard.games.none')}</p>
          <Button onClick={() => navigate('/library')} className="rounded-full">
            {t('wizard.games.addToLibrary')}
          </Button>
        </div>
      ) : (
        <div className="space-y-3">
          {/* ── Filters row: Best-in + Sort ── */}
          <div className="flex items-center gap-2">
            {groupSize > 0 && (
              <div className="flex items-center gap-1.5 flex-1 min-w-0">
                <span className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground shrink-0">{t('wizard.games.bestIn')}</span>
                {Array.from({ length: groupSize }, (_, i) => i + 1).map(n => {
                  const active = playerFilters.includes(n);
                  return (
                    <button
                      key={n}
                      type="button"
                      onClick={() => setPlayerFilters(
                        active ? playerFilters.filter(x => x !== n) : [...playerFilters, n]
                      )}
                      className={cn(
                        "h-7 w-7 rounded-full text-xs font-semibold border transition-colors shrink-0",
                        active
                          ? "bg-purple-500/30 border-purple-400 text-purple-300"
                          : "border-border text-muted-foreground hover:border-purple-400/50 hover:text-foreground"
                      )}
                    >
                      {n}
                    </button>
                  );
                })}
              </div>
            )}
            <div className="flex items-center gap-1.5 shrink-0 ml-auto">
              <span className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{t('wizard.games.sort')}</span>
              <button
                type="button"
                onClick={() => setSortBy(sortBy === 'weight' ? null : 'weight')}
                className={cn(
                  "px-2.5 py-1 rounded-full text-xs font-semibold border transition-colors",
                  sortBy === 'weight'
                    ? "bg-yellow-500/20 border-yellow-400/70 text-yellow-300"
                    : "border-border text-muted-foreground hover:border-yellow-400/50 hover:text-foreground"
                )}
              >
                {t('wizard.games.weight')}
              </button>
              <button
                type="button"
                onClick={() => setSortBy(sortBy === 'rating' ? null : 'rating')}
                className={cn(
                  "px-2.5 py-1 rounded-full text-xs font-semibold border transition-colors",
                  sortBy === 'rating'
                    ? "bg-blue-500/20 border-blue-400/70 text-blue-300"
                    : "border-border text-muted-foreground hover:border-blue-400/50 hover:text-foreground"
                )}
              >
                {t('wizard.games.rating')}
              </button>
            </div>
          </div>

          {/* ── Label + Search ── */}
          <div className="space-y-1.5">
            <span className="text-sm font-medium text-foreground">
              {gameSelectionType === 'poll'
                ? `${t('wizard.games.selectMany')}${selectedGameIds.length > 0 ? ` (${selectedGameIds.length})` : ''}`
                : t('wizard.games.selectOne')}
            </span>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input
                placeholder={t('wizard.games.search')}
                value={gameSearch}
                onChange={(e) => setGameSearch(e.target.value)}
                className="pl-9"
              />
            </div>
          </div>

          {/* ── Game list ── */}
          <div className="space-y-1 max-h-[60vh] overflow-y-auto overscroll-contain pr-1">
            {(() => {
              const expansionsByBggId: Record<string, AvailableGame[]> = {};
              for (const g of availableGames) {
                if (g.subtype === 'boardgameexpansion' && g.parent_bgg_id) {
                  (expansionsByBggId[g.parent_bgg_id] ??= []).push(g);
                }
              }
              const filtered = availableGames.filter(g => {
                if (g.subtype === 'boardgameexpansion') return false;
                if (!g.canonical_name.toLowerCase().includes(gameSearch.toLowerCase())) return false;
                if (playerFilters.length > 0) {
                  return playerFilters.some(n => g.player_count?.[n] === 'Best');
                }
                return true;
              });
              const sorted = [...filtered].sort((a, b) => {
                if (a.incompatible !== b.incompatible) return a.incompatible ? 1 : -1;
                if (sortBy === 'weight') {
                  if (a.weight == null && b.weight == null) return 0;
                  if (a.weight == null) return 1;
                  if (b.weight == null) return -1;
                  return b.weight - a.weight;
                }
                if (sortBy === 'rating') {
                  if (a.average_rating == null && b.average_rating == null) return 0;
                  if (a.average_rating == null) return 1;
                  if (b.average_rating == null) return -1;
                  return b.average_rating - a.average_rating;
                }
                return a.canonical_name.localeCompare(b.canonical_name);
              });

              // editions of the same game are one entry (F5-15)
              const chosenIds = gameSelectionType === 'fixed' ? [fixedGameId] : selectedGameIds;
              return groupEditions(sorted).map((entry) => {
                const game = representativeEdition(entry, (g) => chosenIds.includes(g.id));
                const hasEditions = entry.editions.length > 1;
                const editionsKey = `editions:${entry.key}`;
                const isEditionsOpen = openExpansions.has(editionsKey);
                const toggleEditions = (e: React.MouseEvent) => {
                  e.stopPropagation();
                  setOpenExpansions(prev => {
                    const next = new Set(prev);
                    if (next.has(editionsKey)) next.delete(editionsKey); else next.add(editionsKey);
                    return next;
                  });
                };
                const gameInfo = (
                  <div className="flex-1 min-w-0">
                    <GameRichItem game={game} />
                    {gameSource === 'group' && entry.owners.length > 0 && (
                      <p className="mt-1 text-xs text-muted-foreground" data-testid="game-owners">
                        {t('wizard.games.ownedBy', { owners: ownersLabel(entry.owners) })}
                      </p>
                    )}
                    {hasEditions && (
                      <button
                        type="button"
                        onClick={toggleEditions}
                        className="mt-1 text-xs text-primary hover:underline"
                        data-testid="game-editions-toggle"
                      >
                        {isEditionsOpen ? t('wizard.games.hideEditions') : t('wizard.games.editions', { count: entry.editions.length })}
                      </button>
                    )}
                  </div>
                );
                const editionRows = hasEditions && isEditionsOpen ? entry.editions.map((edition) => {
                  const editionSelected = chosenIds.includes(edition.id);
                  const chooseEdition = (e: React.MouseEvent) => {
                    e.stopPropagation();
                    if (edition.incompatible) return;
                    if (gameSelectionType === 'fixed') handleFixedGameSelect(edition);
                    else handleGameToggle(edition);
                  };
                  return (
                    <div
                      key={edition.id}
                      onClick={chooseEdition}
                      className={cn(
                        "ml-8 flex items-center gap-3 p-2 rounded-lg border transition-colors",
                        edition.incompatible
                          ? "border-border opacity-40 cursor-not-allowed"
                          : editionSelected
                            ? "border-primary bg-primary/10 cursor-pointer"
                            : "border-border hover:bg-secondary/50 cursor-pointer"
                      )}
                      data-testid="game-edition-select"
                    >
                      <p className="flex-1 min-w-0 text-sm font-medium text-foreground truncate">
                        {edition.canonical_name}
                        {edition.year_released && (
                          <span className="ml-2 font-normal text-muted-foreground">({edition.year_released})</span>
                        )}
                      </p>
                      {editionSelected && <Check className="h-4 w-4 text-primary shrink-0" />}
                    </div>
                  );
                }) : null;
                const gameExpansions = expansionsByBggId[game.bgg_id ?? ''] || [];
                const isExpOpen = openExpansions.has(game.id);
                const toggleExpOpen = (e: React.MouseEvent) => {
                  e.stopPropagation();
                  setOpenExpansions(prev => {
                    const next = new Set(prev);
                    if (next.has(game.id)) next.delete(game.id); else next.add(game.id);
                    return next;
                  });
                };
                const expToggleBtn = gameExpansions.length > 0 ? (
                  <button
                    onClick={toggleExpOpen}
                    className="self-center shrink-0 h-5 w-5 rounded-full border border-border flex items-center justify-center text-muted-foreground hover:border-primary hover:text-primary transition-colors"
                  >
                    {isExpOpen ? <Minus className="h-3 w-3" /> : <Plus className="h-3 w-3" />}
                  </button>
                ) : null;


                const expansionRows = isExpOpen ? gameExpansions.map((exp) => {
                  const expChecked = (selectedExpansionsByGame[game.id] || new Set()).has(exp.id);
                  const toggleExp = () => {
                    setSelectedExpansionsByGame(prev => {
                      const set = new Set(prev[game.id] || []);
                      const adding = !set.has(exp.id);
                      if (adding) {
                        set.add(exp.id);
                        // Auto-select parent game
                        if (gameSelectionType === 'poll') {
                          if (!selectedGameIds.includes(game.id))
                            setSelectedGameIds(ids => [...ids, game.id]);
                        } else {
                          setFixedGameId(game.id);
                        }
                      } else {
                        set.delete(exp.id);
                      }
                      return { ...prev, [game.id]: set };
                    });
                  };
                  return (
                    <div
                      key={exp.id}
                      onClick={(e) => { e.stopPropagation(); toggleExp(); }}
                      className={cn(
                        "ml-8 flex items-center gap-3 p-2 rounded-lg border transition-colors cursor-pointer",
                        expChecked ? "border-primary/50 bg-primary/5" : "border-border hover:bg-secondary/50"
                      )}
                    >
                      <Checkbox
                        checked={expChecked}
                        onCheckedChange={toggleExp}
                        onClick={(e) => e.stopPropagation()}
                        className="self-center shrink-0"
                      />
                      {listImage(exp)
                        ? <img src={listImage(exp) ?? undefined} alt="" loading="lazy" decoding="async" className="h-8 w-8 rounded object-cover shrink-0" />
                        : <div className="h-8 w-8 rounded bg-secondary flex items-center justify-center shrink-0"><Dice6 className="h-4 w-4 text-muted-foreground" /></div>
                      }
                      <p className="flex-1 min-w-0 text-sm font-medium text-foreground truncate">{exp.canonical_name}</p>
                    </div>
                  );
                }) : null;

                if (gameSelectionType === 'fixed') {
                  const selected = fixedGameId === game.id;
                  return (
                    <React.Fragment key={entry.key}>
                      <div
                        onClick={() => handleFixedGameSelect(game)}
                        className={cn(
                          "flex items-center gap-3 p-3 rounded-lg border transition-colors",
                          game.incompatible
                            ? "border-border opacity-40 cursor-not-allowed"
                            : selected
                              ? "border-primary bg-primary/10 cursor-pointer"
                              : "border-border hover:bg-secondary/50 cursor-pointer"
                        )}
                        data-testid="fixed-game-select"
                      >
                        {expToggleBtn}
                        {gameInfo}
                        {selected && <Check className="h-4 w-4 text-primary shrink-0 self-center" />}
                      </div>
                      {editionRows}
                      {expansionRows}
                    </React.Fragment>
                  );
                } else {
                  const selected = selectedGameIds.includes(game.id);
                  return (
                    <React.Fragment key={entry.key}>
                      <div
                        onClick={() => !game.incompatible && handleGameToggle(game)}
                        className={cn(
                          "flex items-center gap-3 p-3 rounded-lg border transition-colors",
                          game.incompatible
                            ? "border-border opacity-40 cursor-not-allowed"
                            : selected
                              ? "border-primary bg-primary/10 cursor-pointer"
                              : "border-border hover:bg-secondary/50 cursor-pointer"
                        )}
                      >
                        {expToggleBtn}
                        {gameInfo}
                      </div>
                      {editionRows}
                      {expansionRows}
                    </React.Fragment>
                  );
                }
              });
            })()}
          </div>
        </div>
      )}

      {/* ── Game Source toggle ── */}
      <div>
        {showGameSourcePicker ? (
          <div className="flex items-center gap-2">
            <span className="text-sm text-muted-foreground flex-1">{t('wizard.games.source')}</span>
            <Select
              value={gameSource}
              onValueChange={(v) => { setGameSource(v); setShowGameSourcePicker(false); }}
              data-testid="game-source-select"
            >
              <SelectTrigger className="w-48">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="creator">{t('wizard.games.sourceMine')}</SelectItem>
                <SelectItem value="group">{t('wizard.games.sourceGroup')}</SelectItem>
              </SelectContent>
            </Select>
            <button
              type="button"
              onClick={() => setShowGameSourcePicker(false)}
              className="text-muted-foreground hover:text-foreground transition-colors"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setShowGameSourcePicker(true)}
            className="flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground transition-colors"
          >
            <Users className="h-4 w-4" />
            {gameSource === 'group' ? t('wizard.games.sourceGroup') : t('wizard.games.sourceMine')} · {t('wizard.games.change')}
          </button>
        )}
      </div>

      <div className="flex justify-between pt-2">
        <Button
          variant="outline"
          onClick={() => setStep(3)}
          className="rounded-full gap-2"
        >
          <ArrowLeft className="h-4 w-4" /> {t('common.back')}
        </Button>
        <Button
          onClick={() => setStep(5)}
          disabled={!canProceedStep4}
          className="rounded-full gap-2"
          data-testid="step4-next-btn"
        >
          {t('common.next')} <ArrowRight className="h-4 w-4" />
        </Button>
      </div>
    </CardContent>
  </Card>
);
