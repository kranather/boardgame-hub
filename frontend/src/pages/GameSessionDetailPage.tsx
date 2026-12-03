import { useParams, useNavigate } from 'react-router-dom';
import { Button } from '../components/ui/button';
import { ArrowLeft, Ban } from 'lucide-react';
import { useSessionDetail } from '../components/session-detail/useSessionDetail';
import { Header } from '../components/session-detail/Header';
import { TieBreakBanner } from '../components/session-detail/TieBreakBanner';
import { ResponseBanner } from '../components/session-detail/ResponseBanner';
import { FinalDetails } from '../components/session-detail/FinalDetails';
import { DateSection } from '../components/session-detail/DateSection';
import { GameSection } from '../components/session-detail/GameSection';
import { ParticipantsCard } from '../components/session-detail/ParticipantsCard';
import { ActionBar } from '../components/session-detail/ActionBar';
import { ForceCloseDialog } from '../components/session-detail/ForceCloseDialog';
import { GamePickerSheet } from '../components/session-detail/GamePickerSheet';

// The session detail page: loading and missing states, and the sections laid
// out in the page. State and actions are in useSessionDetail (F5-04).
export const GameSessionDetailPage = () => {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const detail = useSessionDetail({ sessionId, navigate });
  const { loading, notFound, session } = detail;

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  if (notFound) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] text-center space-y-4 animate-fade-in" data-testid="session-not-found">
        <div className="h-16 w-16 rounded-full bg-destructive/10 flex items-center justify-center">
          <Ban className="h-8 w-8 text-destructive" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-foreground">Session no longer available</h1>
          <p className="text-muted-foreground mt-1 max-w-md">
            This game session has been deleted or is no longer accessible. The link you followed (for example from a notification) may be out of date.
          </p>
        </div>
        <div className="flex gap-3">
          <Button variant="outline" className="rounded-full gap-2" onClick={() => navigate('/sessions')}>
            <ArrowLeft className="h-4 w-4" /> Back to sessions
          </Button>
          <Button className="rounded-full" onClick={() => navigate('/')}>
            Go to dashboard
          </Button>
        </div>
      </div>
    );
  }

  if (!session) return null;
  // the sections take the session as loaded
  const loaded = { ...detail, session };

  return (
    <div className="space-y-8 animate-fade-in" data-testid="gamesession-detail">
      <Header {...loaded} navigate={navigate} />
      <TieBreakBanner {...loaded} />
      <ResponseBanner {...loaded} />

      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6 min-w-0">
          <FinalDetails {...loaded} />
          <DateSection {...loaded} />
          <GameSection {...loaded} />
        </div>
        <ParticipantsCard {...loaded} />
      </div>

      <ActionBar {...loaded} />
      <ForceCloseDialog {...loaded} />
      <GamePickerSheet {...loaded} />
    </div>
  );
};

export default GameSessionDetailPage;
