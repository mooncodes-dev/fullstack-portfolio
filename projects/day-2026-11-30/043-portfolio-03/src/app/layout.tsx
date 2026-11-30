import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "캘리그라피 포트폴리오",
  description: "손글씨 캘리그라피 작품을 올리고, 작품 사진을 파일로 업로드할 수 있다. 방문자가 작품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
