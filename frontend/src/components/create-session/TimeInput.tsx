import React from 'react';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/select';

const TIME_HOURS = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, '0'));
const TIME_MINUTES = ['00', '05', '10', '15', '20', '25', '30', '35', '40', '45', '50', '55'];

export const TimeInput = ({ value, onChange }: { value: string; onChange: (value: string) => void }) => {
  const [h = '', m = ''] = value ? value.split(':') : [];
  return (
    <div className="flex items-center gap-1">
      <Select value={h} onValueChange={(val) => onChange(`${val}:${m || '00'}`)}>
        <SelectTrigger className="w-[4.5rem] h-8 text-sm px-2">
          <SelectValue placeholder="HH" />
        </SelectTrigger>
        <SelectContent>
          {TIME_HOURS.map(hh => <SelectItem key={hh} value={hh}>{hh}</SelectItem>)}
        </SelectContent>
      </Select>
      <span className="text-muted-foreground font-bold text-sm">:</span>
      <Select value={m} onValueChange={(val) => onChange(`${h || '12'}:${val}`)}>
        <SelectTrigger className="w-[4.5rem] h-8 text-sm px-2">
          <SelectValue placeholder="MM" />
        </SelectTrigger>
        <SelectContent>
          {TIME_MINUTES.map(mm => <SelectItem key={mm} value={mm}>{mm}</SelectItem>)}
        </SelectContent>
      </Select>
    </div>
  );
};
