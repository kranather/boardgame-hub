import { Capacitor } from '@capacitor/core';
import { App } from '@capacitor/app';

export function registerDeepLinkHandler(navigate) {
  if (!Capacitor.isNativePlatform()) {
    return () => {};
  }

  const handle = ({ url }) => {
    try {
      const { pathname, search, hash } = new URL(url);
      navigate(`${pathname}${search}${hash}`);
    } catch (err) {
      // eslint-disable-next-line no-console
      console.error('[DeepLink] failed to parse url:', url, err);
    }
  };

  const listenerPromise = App.addListener('appUrlOpen', handle);

  return () => {
    listenerPromise.then((l) => l.remove()).catch(() => {});
  };
}
