import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "베이킹 포트폴리오",
  description: "구운 빵과 케이크 작품을 사진과 함께 올리고, 빵 이름으로 작품을 검색할 수 있다. 방문자가 작품에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
