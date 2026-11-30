import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 홈카페 운영 블로그",
  description: "집에서 운영하는 홈카페 메뉴와 분위기를 기록하고, 메뉴 사진을 파일로 업로드할 수 있다. 방문자가 글에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
