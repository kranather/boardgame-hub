// GamePickerSheet of the session detail page (F5-04). Renders the state of useSessionDetail.
import { t } from 'i18next';
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '../ui/sheet';
import GameRichItem from '../GameRichItem';
import type { SessionDetail } from './useSessionDetail';

export const GamePickerSheet = ({ addingGame, availableGames, handleAddGameOption, loadingGames, setAddingGame }: Pick<SessionDetail, 'addingGame' | 'availableGames' | 'handleAddGameOption' | 'loadingGames' | 'setAddingGame'>) => (
  <Sheet open={addingGame} onOpenChange={setAddingGame}>
    <SheetContent side="right" className="w-full sm:max-w-md overflow-y-auto">
      <SheetHeader>
        <SheetTitle>{t('session.addGameTitle')}</SheetTitle>
        <SheetDescription>{t('session.addGameDescription')}</SheetDescription>
      </SheetHeader>
      <div className="mt-4 space-y-2">
        {loadingGames ? (
          <div className="flex items-center justify-center py-8">
            <div className="animate-spin rounded-full h-6 w-6 border-2 border-primary border-t-transparent" />
          </div>
        ) : availableGames.length === 0 ? (
          <p className="text-muted-foreground text-sm">{t('session.noGames')}</p>
        ) : (
          availableGames.map(game => (
            <div
              key={game.id}
              onClick={() => handleAddGameOption(game)}
              className="p-3 rounded-lg border border-border hover:bg-secondary/50 cursor-pointer transition-colors"
            >
              <GameRichItem game={game} />
            </div>
          ))
        )}
      </div>
    </SheetContent>
  </Sheet>
);
