import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { toast } from 'sonner';
import { ResendVerification, RESEND_WAIT_SECONDS } from './ResendVerification';

const mockResend = jest.fn();
jest.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({ resendVerification: mockResend }),
}));
// The ui components import through the "@/" alias, which Jest does not know
jest.mock('./ui/button', () => ({ Button: (props) => <button {...props} /> }));
jest.mock('./ui/input', () => ({ Input: (props) => <input {...props} /> }));
jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));

globalThis.IS_REACT_ACT_ENVIRONMENT = true;

describe('ResendVerification', () => {
  let container;
  let root;

  const render = async (props) => {
    await act(async () => {
      root.render(<ResendVerification {...props} />);
    });
  };
  const button = () => container.querySelector('[data-testid="resend-verification-btn"]');
  const input = () => container.querySelector('[data-testid="resend-email-input"]');
  const click = async () => {
    await act(async () => {
      button().dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
  };
  const type = async (value) => {
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    await act(async () => {
      setter.call(input(), value);
      input().dispatchEvent(new Event('input', { bubbles: true }));
    });
  };

  beforeEach(() => {
    jest.useFakeTimers();
    mockResend.mockReset().mockResolvedValue('A new verification email has been sent.');
    toast.success.mockReset();
    toast.error.mockReset();
    container = document.createElement('div');
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => root.unmount());
    jest.useRealTimers();
  });

  it('with a known email asks nothing and sends it', async () => {
    await render({ email: 'ann@example.com' });
    expect(input()).toBeNull();

    await click();

    expect(mockResend).toHaveBeenCalledWith('ann@example.com');
    expect(toast.success).toHaveBeenCalledWith('A new verification email has been sent.');
  });

  it('without an email asks for it and stays disabled until it is typed', async () => {
    await render({});
    expect(button().disabled).toBe(true);

    await type('  ann@example.com ');

    expect(button().disabled).toBe(false);
    await click();
    expect(mockResend).toHaveBeenCalledWith('ann@example.com');
  });

  it('waits a minute before it can be used again', async () => {
    await render({ email: 'ann@example.com' });
    await click();
    expect(button().disabled).toBe(true);
    expect(button().textContent).toContain(`${RESEND_WAIT_SECONDS}s`);

    // one second at a time: each tick sets the next one after rendering
    for (let i = 0; i < RESEND_WAIT_SECONDS; i += 1) {
      await act(async () => {
        jest.advanceTimersByTime(1000);
      });
    }

    expect(button().disabled).toBe(false);
    expect(button().textContent).toBe('Resend verification email');
  });

  it('shows the wait the backend asks for when there are too many requests', async () => {
    mockResend.mockRejectedValue({
      response: { status: 429, data: { detail: 'Too many attempts. Please wait 60 minutes and try again.' } },
    });
    await render({ email: 'ann@example.com' });

    await click();

    expect(toast.error).toHaveBeenCalledWith('Too many attempts. Please wait 60 minutes and try again.');
    expect(button().disabled).toBe(false);
  });
});
