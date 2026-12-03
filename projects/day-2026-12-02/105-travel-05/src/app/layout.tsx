import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 간이역 기차 여행 일지",
  description: "기차 여행 노선과 차창 풍경을 공유하고, 노선 사진을 파일로 업로드할 수 있다. 방문자가 여행기에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
