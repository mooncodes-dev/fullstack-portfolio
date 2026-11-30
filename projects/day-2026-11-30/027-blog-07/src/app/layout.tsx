import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 도시락 만들기 블로그",
  description: "매일 싸는 도시락과 레시피를 기록하고, 도시락 사진을 파일로 업로드할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
