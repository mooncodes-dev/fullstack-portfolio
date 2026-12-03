import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "드라마 OST 추천 사이트",
  description: "드라마 OST 명곡을 추천하고, 드라마 이름으로 곡을 검색할 수 있다. 방문자가 곡에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
