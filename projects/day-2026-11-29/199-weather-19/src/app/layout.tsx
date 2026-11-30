import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "봄 소풍 날씨 기록 페이지",
  description: "봄 소풍일의 날씨와 꽃 개화 소식을 기록하고, 장소 이름으로 검색할 수 있다. 방문자가 기록에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
