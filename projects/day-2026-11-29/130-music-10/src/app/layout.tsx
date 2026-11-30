import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "로파이 음악 감상 페이지",
  description: "좋아하는 로파이 음악과 작업용 플레이리스트를 공유하고, 방문자가 곡에 댓글을 남길 수 있다. 곡에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
