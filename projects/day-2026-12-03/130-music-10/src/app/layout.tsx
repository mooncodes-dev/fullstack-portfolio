import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "밴드 음악 공유 플랫폼",
  description: "인디 밴드의 음악과 공연 소식을 공유하고, 방문자가 곡에 좋아요를 누를 수 있다. 밴드 이름으로 곡을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
