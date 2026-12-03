import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 케이팝 댄스 연습 기록 페이지",
  description: "댄스 안무와 연습 영상을 공유하고, 안무 사진을 파일로 업로드할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
