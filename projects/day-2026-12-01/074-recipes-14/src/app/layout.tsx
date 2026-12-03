import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "수제 버거 레시피 사이트",
  description: "수제 버거 레시피와 패티 조합을 공유하고, 버거 사진을 파일로 업로드할 수 있다. 방문자가 레시피에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
