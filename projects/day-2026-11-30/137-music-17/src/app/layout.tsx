import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "뮤지컬 넘버 추천 사이트",
  description: "뮤지컬 명곡 넘버를 추천하고, 뮤지컬 이름으로 곡을 검색할 수 있다. 방문자가 곡에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
