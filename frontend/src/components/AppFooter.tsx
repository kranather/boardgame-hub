import { Dice6 } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { PRIVACY_POLICY_URL } from '../lib/legal';

export const AppFooter = ({ className = '' }) => {
  const { t } = useTranslation();
  return (
  <footer className={`border-t border-border py-6 px-4 sm:px-6 lg:px-8 ${className}`}>
    <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4">
      <div className="flex items-center gap-2">
        <Dice6 className="h-5 w-5 text-primary" />
        <span className="font-semibold text-foreground text-sm">BoardGame Hub</span>
      </div>
      <div className="flex items-center gap-2">
        <img
          src="https://cf.geekdo-images.com/HZy35cmzmmyV9BarSuk6ug__imagepage/img/FOGhR5OgYhcg-1jdqT5i5W8Xfbg=/fit-in/900x600/filters:no_upscale():strip_icc()/pic7779581.png"
          alt={t('footer.poweredBy')}
          className="h-7 w-auto"
        />
      </div>
      <p className="text-xs text-muted-foreground">
        {t('footer.rights')} ·{' '}
        <a href={PRIVACY_POLICY_URL} className="underline hover:text-foreground">{t('nav.privacy')}</a>
      </p>
    </div>
  </footer>
  );
};

export default AppFooter;
