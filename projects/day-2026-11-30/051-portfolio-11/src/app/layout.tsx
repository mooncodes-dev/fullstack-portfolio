import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "게임 개발 포트폴리오",
  description: "만든 미니 게임과 플레이 영상을 정리하고, 게임 이름으로 검색할 수 있다. 방문자가 게임에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
