import type { ReactNode } from 'react';

type LayoutProps = {
  top: ReactNode;
  left: ReactNode;
  right: ReactNode;
};

export default function Layout({ top, left, right }: LayoutProps) {
  return (
    <div className="app-shell">
      <header className="top-strip">{top}</header>
      <main className="main-grid">
        <section className="map-column">{left}</section>
        <aside className="panel-column">{right}</aside>
      </main>
    </div>
  );
}
