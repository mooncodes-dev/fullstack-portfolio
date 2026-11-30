import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 고향 음식 소개 페이지",
  description: "고향의 대표 음식과 맛집을 소개하고, 음식 이름으로 검색할 수 있다. 방문자가 음식에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
