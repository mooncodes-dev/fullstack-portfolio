import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "순례길 여행 일지 사이트",
  description: "순례길 여행 일지와 순례 정보를 공유하고, 순례길 사진을 파일로 업로드할 수 있다. 방문자가 일지에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
