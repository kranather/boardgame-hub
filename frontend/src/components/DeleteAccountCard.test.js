import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { toast } from 'sonner';
import { DeleteAccountCard } from './DeleteAccountCard';

const mockDeleteAccount = jest.fn();
const mockNavigate = jest.fn();
let mockUser;

jest.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({ user: mockUser, deleteAccount: mockDeleteAccount }),
}));
// virtual: Jest does not resolve the package (ESM only)
jest.mock('react-router-dom', () => ({ useNavigate: () => mockNavigate }), { virtual: true });
jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));
// The ui components import through the "@/" alias, which Jest does not know
jest.mock('./ui/button', () => ({ Button: (props) => <button {...props} /> }));
jest.mock('./ui/input', () => ({ Input: (props) => <input {...props} /> }));
jest.mock('./ui/label', () => ({ Label: (props) => <label {...props} /> }));
jest.mock('./ui/card', () => ({
  Card: ({ children, ...p }) => <div {...p}>{children}</div>,
  CardHeader: ({ children }) => <div>{children}</div>,
  CardTitle: ({ children }) => <h2>{children}</h2>,
  CardDescription: ({ children }) => <p>{children}</p>,
  CardContent: ({ children }) => <div>{children}</div>,
}));

globalThis.IS_REACT_ACT_ENVIRONMENT = true;

describe('DeleteAccountCard', () => {
  let container;
  let root;

  const byId = (id) => container.querySelector(`[data-testid="${id}"]`);
  const render = async () => {
    await act(async () => {
      root.render(<DeleteAccountCard />);
    });
  };
  const click = async (id) => {
    await act(async () => {
      byId(id).dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
  };
  const type = async (id, value) => {
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    await act(async () => {
      setter.call(byId(id), value);
      byId(id).dispatchEvent(new Event('input', { bubbles: true }));
    });
  };

  beforeEach(() => {
    mockUser = { nickname: 'Ann', google_calendar_id: null };
    mockDeleteAccount.mockReset().mockResolvedValue(undefined);
    mockNavigate.mockReset();
    toast.success.mockReset();
    toast.error.mockReset();
    container = document.createElement('div');
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => root.unmount());
  });

  it('shows nothing destructive until the button is pressed', async () => {
    await render();
    expect(byId('delete-account-confirm')).toBeNull();

    await click('delete-account-open-btn');

    expect(byId('delete-account-confirm')).not.toBeNull();
    expect(byId('delete-account-confirm-btn').disabled).toBe(true);
  });

  it('enables the deletion only when the nickname is typed exactly', async () => {
    await render();
    await click('delete-account-open-btn');

    await type('delete-account-nickname', 'ann');
    expect(byId('delete-account-confirm-btn').disabled).toBe(true);

    await type('delete-account-nickname', 'Ann');
    expect(byId('delete-account-confirm-btn').disabled).toBe(false);
  });

  it('deletes, tells the user and goes to the home page', async () => {
    await render();
    await click('delete-account-open-btn');
    await type('delete-account-nickname', 'Ann');

    await click('delete-account-confirm-btn');

    expect(mockDeleteAccount).toHaveBeenCalledWith('Ann', false);
    expect(toast.success).toHaveBeenCalled();
    expect(mockNavigate).toHaveBeenCalledWith('/');
  });

  it('offers to delete the Google calendar only to who has one', async () => {
    await render();
    await click('delete-account-open-btn');
    expect(byId('delete-account-calendar')).toBeNull();
    await act(async () => root.unmount());

    mockUser = { nickname: 'Ann', google_calendar_id: 'cal' };
    root = createRoot(container);
    await render();
    await click('delete-account-open-btn');
    await click('delete-account-calendar');
    await type('delete-account-nickname', 'Ann');
    await click('delete-account-confirm-btn');

    expect(mockDeleteAccount).toHaveBeenCalledWith('Ann', true);
  });

  it('shows the error and stays on the page when the deletion fails', async () => {
    mockDeleteAccount.mockRejectedValue({ response: { data: { detail: 'The nickname does not match' } } });
    await render();
    await click('delete-account-open-btn');
    await type('delete-account-nickname', 'Ann');

    await click('delete-account-confirm-btn');

    expect(toast.error).toHaveBeenCalledWith('The nickname does not match');
    expect(mockNavigate).not.toHaveBeenCalled();
    expect(byId('delete-account-confirm-btn').disabled).toBe(false);
  });
});
