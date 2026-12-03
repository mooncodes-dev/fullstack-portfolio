import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "바리스타의 자기소개 페이지",
  description: "바리스타 경력과 원두 취향을 소개하고, 원두 이름으로 소개글을 검색할 수 있다. 방문자가 소개글에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
