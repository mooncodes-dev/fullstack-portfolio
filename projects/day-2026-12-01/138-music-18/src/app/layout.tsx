import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "버스킹 공연 추천 사이트",
  description: "거리 버스킹 공연과 연주자를 추천하고, 공연장 사진을 파일로 업로드할 수 있다. 방문자가 공연에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
