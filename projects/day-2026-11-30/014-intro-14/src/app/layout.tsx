import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 향수 컬렉션 소개 페이지",
  description: "모은 향수와 향 설명을 소개하고, 향수 이름으로 검색할 수 있다. 방문자가 향수에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
