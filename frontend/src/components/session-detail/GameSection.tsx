// GameSection of the session detail page (F5-04). Renders the state of useSessionDetail.
import { t } from 'i18next';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Button } from '../ui/button';
import { Checkbox } from '../ui/checkbox';
import { Dice6, Trash2, Plus } from 'lucide-react';
import GameRichItem from '../GameRichItem';
import { cn } from '../../lib/utils';
import { listImage } from '../../lib/library';
import type { SessionDetail } from './useSessionDetail';

export const GameSection = ({ acceptedCount, canVote, games, handleOpenGamePicker, handleRemoveGameOption, isAdmin, selectedExpansionVotesByOption, selectedGameOptions, session, toggleExpansionVote, toggleGameOption }: Pick<SessionDetail, 'acceptedCount' | 'canVote' | 'games' | 'handleOpenGamePicker' | 'handleRemoveGameOption' | 'isAdmin' | 'selectedExpansionVotesByOption' | 'selectedGameOptions' | 'session' | 'toggleExpansionVote' | 'toggleGameOption'>) => (
  <Card className="bg-card border-border">
    <CardHeader>
      <CardTitle className="text-xl flex items-center gap-2">
        <Dice6 className="h-5 w-5" /> {t('session.game')}
      </CardTitle>
      <CardDescription>
        {session.game_selection_type === 'fixed' ? t('session.selectedGame') : t('session.voteGame')}
      </CardDescription>
    </CardHeader>
    <CardContent>
      {session.game_selection_type === 'fixed' ? (
        <>
          {session.fixed_boardgame_id && games[session.fixed_boardgame_id] ? (
            <div className="p-3 rounded-lg bg-secondary/50">
              <GameRichItem game={games[session.fixed_boardgame_id]} acceptedCount={acceptedCount} />
            </div>
          ) : (
            <div className="p-4 rounded-lg bg-secondary/50">
              <p className="font-medium text-foreground">{t('session.noGameSelected')}</p>
            </div>
          )}
          {(session.fixed_expansion_ids?.length ?? 0) > 0 && (
            <div className="mt-2 space-y-1">
              {session.fixed_expansion_ids?.map(eid => {
                const exp = games[eid];
                if (!exp) return null;
                return (
                  <div key={eid} className="ml-6 flex items-center gap-3 p-2 rounded-lg border border-primary/30 bg-primary/5">
                    <Checkbox checked disabled className="self-center shrink-0" />
                    {listImage(exp)
                      ? <img src={listImage(exp) ?? undefined} alt="" loading="lazy" decoding="async" className="h-8 w-8 rounded object-cover shrink-0" />
                      : <div className="h-8 w-8 rounded bg-secondary flex items-center justify-center shrink-0"><Dice6 className="h-4 w-4 text-muted-foreground" /></div>
                    }
                    <p className="flex-1 min-w-0 text-sm font-medium text-foreground truncate">{exp.canonical_name}</p>
                  </div>
                );
              })}
            </div>
          )}
        </>
      ) : session.game_poll ? (
        <div className="space-y-4">
          <div className="space-y-2">
            {session.game_poll.options.map((option) => {
              const game = games[option.boardgame_id];
              const voteCount = (session.game_poll?.votes ?? []).filter(v => v.option_id === option.id).length;
              const checked = selectedGameOptions.has(option.id);

              const expansionSubList = (option.expansion_ids || []).length > 0 ? (
                <div className="mt-1 space-y-1">
                  {(option.expansion_ids || []).map(eid => {
                    const exp = games[eid];
                    if (!exp) return null;
                    const expChecked = (selectedExpansionVotesByOption[option.id] || new Set()).has(eid);
                    return (
                      <div
                        key={eid}
                        onClick={() => canVote && toggleExpansionVote(option.id, eid)}
                        className={cn(
                          "ml-6 flex items-center gap-3 p-2 rounded-lg border transition-colors",
                          canVote ? "cursor-pointer" : "cursor-default",
                          expChecked ? "border-primary/50 bg-primary/5" : "border-border hover:bg-secondary/50"
                        )}
                      >
                        {listImage(exp)
                          ? <img src={listImage(exp) ?? undefined} alt="" loading="lazy" decoding="async" className="h-8 w-8 rounded object-cover shrink-0" />
                          : <div className="h-8 w-8 rounded bg-secondary flex items-center justify-center shrink-0"><Dice6 className="h-4 w-4 text-muted-foreground" /></div>
                        }
                        <p className="flex-1 min-w-0 text-sm font-medium text-foreground truncate">{exp.canonical_name}</p>
                      </div>
                    );
                  })}
                </div>
              ) : null;

              const removeBtn = isAdmin && session.status === 'voting' && voteCount === 0 && (
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 text-destructive hover:bg-destructive/10 shrink-0"
                  onClick={(e) => { e.stopPropagation(); handleRemoveGameOption(option.id); }}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              );

              if (session.status === 'voting' && game) {
                return (
                  <div key={option.id}>
                    <div
                      onClick={() => canVote && toggleGameOption(option.id)}
                      className={cn(
                        "flex items-center gap-3 p-3 rounded-lg border transition-colors",
                        canVote
                          ? checked
                            ? "border-primary bg-primary/10 cursor-pointer"
                            : "border-border hover:bg-secondary/50 cursor-pointer"
                          : "border-border cursor-default"
                      )}
                    >
                      <GameRichItem game={game} acceptedCount={acceptedCount} voteCount={voteCount} />
                      {removeBtn}
                    </div>
                    {expansionSubList}
                  </div>
                );
              }

              return (
                <div key={option.id}>
                  <div className="flex items-center gap-3 p-3 rounded-lg bg-secondary/50">
                    {game ? (
                      <GameRichItem game={game} acceptedCount={acceptedCount} voteCount={voteCount} />
                    ) : (
                      <p className="font-medium text-foreground">{t('session.unknownGame')}</p>
                    )}
                    {removeBtn}
                  </div>
                  {expansionSubList}
                </div>
              );
            })}
          </div>

          {isAdmin && session.status === 'voting' && (
            <Button
              variant="outline"
              size="sm"
              className="rounded-full gap-2"
              onClick={handleOpenGamePicker}
            >
              <Plus className="h-3.5 w-3.5" /> {t('session.addGame')}
            </Button>
          )}
        </div>
      ) : (
        <p className="text-muted-foreground">{t('session.noGamePoll')}</p>
      )}
    </CardContent>
  </Card>
);
