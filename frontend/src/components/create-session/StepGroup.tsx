// Step 1: the play group. Renders the state of useCreateSessionForm (F5-03).
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card';
import { Button } from '../ui/button';
import { Label } from '../ui/label';
import { RadioGroup, RadioGroupItem } from '../ui/radio-group';
import { ArrowRight, Users } from 'lucide-react';
import { cn } from '../../lib/utils';
import type { CreateSessionForm } from './useCreateSessionForm';

export const StepGroup = ({ canProceedStep1, groups, selectedGroup, setSelectedGroup, setStep, navigate }: Pick<CreateSessionForm, 'canProceedStep1' | 'groups' | 'selectedGroup' | 'setSelectedGroup' | 'setStep'> & { navigate: (path: string) => void }) => (
  <Card className="bg-card border-border">
    <CardHeader>
      <CardTitle className="text-xl flex items-center gap-2">
        <Users className="h-5 w-5" /> Select Play Group
      </CardTitle>
      <CardDescription>
        Choose which group this session is for
      </CardDescription>
    </CardHeader>
    <CardContent className="space-y-4">
      {groups.length === 0 ? (
        <div className="text-center py-8">
          <Users className="h-12 w-12 mx-auto text-muted-foreground mb-3" />
          <p className="text-muted-foreground mb-4">You need to be in a group first</p>
          <Button onClick={() => navigate('/groups')} className="rounded-full">
            Create or Join Group
          </Button>
        </div>
      ) : (
        <RadioGroup value={selectedGroup} onValueChange={setSelectedGroup}>
          {groups.map((group) => (
            <div 
              key={group.id}
              className={cn(
                "flex items-center gap-3 p-4 rounded-lg border transition-colors cursor-pointer",
                selectedGroup === group.id 
                  ? "border-primary bg-primary/10" 
                  : "border-border hover:bg-secondary/50"
              )}
              onClick={() => setSelectedGroup(group.id)}
            >
              <RadioGroupItem value={group.id} id={group.id} />
              <Label htmlFor={group.id} className="flex-1 cursor-pointer">
                <p className="font-medium text-foreground">{group.name}</p>
                <p className="text-sm text-muted-foreground">{group.members.length} members</p>
              </Label>
            </div>
          ))}
        </RadioGroup>
      )}
      <div className="flex justify-end pt-4">
        <Button 
          onClick={() => setStep(2)} 
          disabled={!canProceedStep1}
          className="rounded-full gap-2"
          data-testid="step1-next-btn"
        >
          Next <ArrowRight className="h-4 w-4" />
        </Button>
      </div>
    </CardContent>
  </Card>
);
