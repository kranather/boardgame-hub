import { shouldRetry, createQueryClient } from './queryClient';

describe('shouldRetry', () => {
  it('does not ask again after a refusal (4xx): it would be refused again', () => {
    expect(shouldRetry(0, { response: { status: 404 } })).toBe(false);
    expect(shouldRetry(0, { response: { status: 403 } })).toBe(false);
  });

  it('asks once more after a server error or no answer', () => {
    expect(shouldRetry(0, { response: { status: 500 } })).toBe(true);
    expect(shouldRetry(0, new Error('Network Error'))).toBe(true);
    expect(shouldRetry(1, { response: { status: 500 } })).toBe(false);
  });
});

describe('createQueryClient', () => {
  it('reloads when the user comes back to the tab, and never polls by itself', () => {
    const options = createQueryClient().getDefaultOptions().queries!;
    expect(options.refetchOnWindowFocus).toBe(true);
    expect(options.refetchInterval).toBeUndefined();
    expect(options.refetchIntervalInBackground).toBeUndefined(); // default: false
  });
});
