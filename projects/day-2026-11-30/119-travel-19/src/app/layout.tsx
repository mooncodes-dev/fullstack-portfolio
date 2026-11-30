import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "별보기 여행 일지 사이트",
  description: "별보기 명소와 은하수 사진을 공유하고, 명소 사진을 파일로 업로드할 수 있다. 방문자가 일지에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
