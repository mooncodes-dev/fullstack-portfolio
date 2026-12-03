import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "샌드위치 레시피 사이트",
  description: "샌드위치 레시피와 속재료 조합을 공유하고, 재료로 레시피를 검색할 수 있다. 방문자가 레시피에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
