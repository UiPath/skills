import { AuthProvider, useAuth } from './hooks/useAuth';

function AppContent() {
  const { isAuthenticated, isLoading, error, login, logout } = useAuth();

  if (isLoading) return <div className="p-8">Loading...</div>;

  // Reached only after sign-out or a failed sign-in — on load the app signs in
  // automatically. The button is a manual retry, never an automatic one.
  if (!isAuthenticated) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="max-w-sm w-full bg-white rounded-lg shadow p-8 text-center">
          <h1 className="text-2xl font-semibold mb-2">
            {error ? 'Sign-in failed' : 'Signed out'}
          </h1>
          <p className={`mb-6 ${error ? 'text-red-600' : 'text-gray-600'}`}>
            {error ?? 'Sign in with your UiPath account to continue.'}
          </p>
          <button
            onClick={login}
            className="w-full py-2 px-4 bg-blue-600 text-white rounded hover:bg-blue-700"
          >
            Sign in with UiPath
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen">
      <header className="flex justify-end items-center p-4 border-b">
        <button
          onClick={logout}
          className="text-sm text-gray-600 hover:text-gray-900"
        >
          Sign out
        </button>
      </header>
      <main className="p-8">
        <h1 className="text-2xl font-semibold">Orders board</h1>
        <p className="mt-2 text-gray-600">Open orders, by status.</p>
      </main>
    </div>
  );
}

function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}

export default App;
