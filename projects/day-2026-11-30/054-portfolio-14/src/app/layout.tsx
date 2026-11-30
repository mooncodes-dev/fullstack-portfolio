import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "메이크업 포트폴리오",
  description: "메이크업 룩과 사용 제품을 정리하고, 룩 사진을 파일로 업로드할 수 있다. 방문자가 룩에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
