import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "조향사 포트폴리오",
  description: "조향한 향수와 향 노트를 소개하고, 향수를 추가·수정·삭제할 수 있다. 방문자가 향수에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
