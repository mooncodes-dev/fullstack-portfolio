import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수면 유도 음악 사이트",
  description: "잠들 때 듣는 잔잔한 음악을 공유하고, 곡 이름으로 음악을 검색할 수 있다. 방문자가 곡에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
