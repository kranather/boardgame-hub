import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { toast } from 'sonner';
import { SignOutEverywhereCard } from './SignOutEverywhereCard';

const mockLogoutAll = jest.fn();
const mockNavigate = jest.fn();

jest.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ logoutAll: mockLogoutAll }) }));
// virtual: Jest does not resolve the package (ESM only)
jest.mock('react-router-dom', () => ({ useNavigate: () => mockNavigate }), { virtual: true });
jest.mock('sonner', () => ({ toast: { success: jest.fn(), error: jest.fn() } }));
// The ui components import through the "@/" alias, which Jest does not know
jest.mock('./ui/button', () => ({ Button: (props) => <button {...props} /> }));
jest.mock('./ui/card', () => ({
  Card: ({ children, ...p }) => <div {...p}>{children}</div>,
  CardHeader: ({ children }) => <div>{children}</div>,
  CardTitle: ({ children }) => <h2>{children}</h2>,
  CardDescription: ({ children }) => <p>{children}</p>,
  CardContent: ({ children }) => <div>{children}</div>,
}));

globalThis.IS_REACT_ACT_ENVIRONMENT = true;

describe('SignOutEverywhereCard', () => {
  let container;
  let root;

  const click = async () => {
    await act(async () => {
      container.querySelector('[data-testid="sign-out-everywhere-btn"]')
        .dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
  };

  beforeEach(async () => {
    mockLogoutAll.mockReset().mockResolvedValue(undefined);
    mockNavigate.mockReset();
    toast.success.mockReset();
    toast.error.mockReset();
    container = document.createElement('div');
    root = createRoot(container);
    await act(async () => root.render(<SignOutEverywhereCard />));
  });

  afterEach(async () => {
    await act(async () => root.unmount());
  });

  it('signs out everywhere and goes to the login page', async () => {
    await click();

    expect(mockLogoutAll).toHaveBeenCalled();
    expect(toast.success).toHaveBeenCalled();
    expect(mockNavigate).toHaveBeenCalledWith('/auth');
  });

  it('stays on the page and says why when it fails', async () => {
    mockLogoutAll.mockRejectedValue({ response: { data: { detail: 'Session revoked' } } });

    await click();

    expect(toast.error).toHaveBeenCalledWith('Session revoked');
    expect(mockNavigate).not.toHaveBeenCalled();
  });
});
