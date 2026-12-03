import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "영화 음악 추천 플랫폼",
  description: "영화 음악과 OST를 추천하고, 방문자가 곡에 좋아요를 누를 수 있다. 영화 제목으로 곡을 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
