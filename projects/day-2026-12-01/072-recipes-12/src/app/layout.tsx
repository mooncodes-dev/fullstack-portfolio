import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "리조또 레시피 사이트",
  description: "리조또 레시피와 쌀 종류별 조리법을 공유하고, 리조또 사진을 파일로 업로드할 수 있다. 방문자가 레시피에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
